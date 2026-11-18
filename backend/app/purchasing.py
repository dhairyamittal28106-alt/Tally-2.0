from uuid import uuid4

from sqlalchemy import select, text

from .accounting import (
    account,
    audit,
    fail,
    invoice_values,
    post_invoice,
    validate_date,
    write_access,
)
from .inventory import product as inventory_product
from .inventory import warehouse as inventory_warehouse
from .models import Invoice, PurchaseOrder
from .schemas import InvoiceInput, ItemInput, PurchaseOrderBillInput, PurchaseOrderInput


def validate_purchase_order(db, user, payload):
    write_access(user)
    supplier = account(db, user, payload.supplier_id)
    if supplier.category != "supplier":
        fail("Select a supplier account for this purchase order.")
    if payload.expected_date < payload.order_date:
        fail("Expected delivery cannot be before the order date.")
    for item in payload.items:
        if item.product_id:
            inventory_product(db, user, item.product_id)
            if not item.warehouse_id:
                fail("Select a warehouse for each tracked product.")
            inventory_warehouse(db, user, item.warehouse_id)
        elif item.warehouse_id:
            fail("A warehouse can only be selected for a tracked product.")
    preview = InvoiceInput(
        kind="purchase",
        party_id=supplier.id,
        date=payload.order_date,
        due_date=payload.expected_date,
        items=payload.items,
        request_key=payload.request_key,
    )
    items, subtotal, tax = invoice_values(preview)
    return supplier, items, subtotal, tax


def purchase_order_view(db, user, order):
    supplier = account(db, user, order.supplier_id)
    invoice = (
        db.scalar(
            select(Invoice).where(
                Invoice.id == order.invoice_id,
                Invoice.company_id == user.company_id,
            )
        )
        if order.invoice_id
        else None
    )
    return {
        "id": order.id,
        "number": order.number,
        "supplier_id": order.supplier_id,
        "supplier": supplier.name,
        "order_date": str(order.order_date),
        "expected_date": str(order.expected_date),
        "items": order.items,
        "subtotal": str(order.subtotal),
        "tax": str(order.tax),
        "total": str(order.total),
        "status": order.status,
        "invoice_id": invoice.id if invoice else None,
        "invoice_number": invoice.number if invoice else None,
    }


def create_purchase_order(db, user, payload):
    write_access(user)
    db.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"),
        {"key": f"{user.company_id}:{payload.request_key}"},
    )
    supplier, items, subtotal, tax = validate_purchase_order(db, user, payload)
    existing = db.scalar(
        select(PurchaseOrder).where(
            PurchaseOrder.company_id == user.company_id,
            PurchaseOrder.request_key == payload.request_key,
        )
    )
    if existing:
        if (
            existing.supplier_id != supplier.id
            or existing.order_date != payload.order_date
            or existing.expected_date != payload.expected_date
            or existing.items != items
        ):
            fail("This request key belongs to a different purchase order.", 409)
        return existing
    order = PurchaseOrder(
        company_id=user.company_id,
        supplier_id=supplier.id,
        number=f"PO-{uuid4().hex[:8].upper()}",
        order_date=payload.order_date,
        expected_date=payload.expected_date,
        items=items,
        subtotal=subtotal,
        tax=tax,
        total=subtotal + tax,
        status="open",
        request_key=payload.request_key,
        created_by=user.id,
    )
    db.add(order)
    db.flush()
    audit(db, user, "Purchase order created", f"{order.number} · {supplier.name}")
    return order


def list_purchase_orders(db, user):
    rows = db.execute(
        select(PurchaseOrder)
        .where(PurchaseOrder.company_id == user.company_id)
        .order_by(PurchaseOrder.order_date.desc(), PurchaseOrder.created_at.desc())
        .limit(500)
    ).scalars()
    return [purchase_order_view(db, user, order) for order in rows]


def create_bill_from_purchase_order(db, user, order_id, payload: PurchaseOrderBillInput):
    write_access(user)
    order = db.scalar(
        select(PurchaseOrder)
        .where(
            PurchaseOrder.id == order_id,
            PurchaseOrder.company_id == user.company_id,
        )
        .with_for_update()
    )
    if not order:
        fail("Purchase order not found.", 404)
    if order.status == "billed" and order.invoice_id:
        return db.scalar(select(Invoice).where(Invoice.id == order.invoice_id))
    if order.status != "open":
        fail("Only open purchase orders can be converted to a bill.", 409)
    if payload.date < order.order_date:
        fail("Bill date cannot be before the purchase order date.")
    if payload.due_date < payload.date:
        fail("Due date cannot be before the bill date.")
    validate_date(db, user, payload.date)
    items = [ItemInput.model_validate(item) for item in order.items]
    bill = post_invoice(
        db,
        user,
        InvoiceInput(
            kind="purchase",
            party_id=order.supplier_id,
            date=payload.date,
            due_date=payload.due_date,
            items=items,
            request_key=payload.request_key,
        ),
    )
    order.status = "billed"
    order.invoice_id = bill.id
    audit(
        db,
        user,
        "Purchase order billed",
        f"{order.number} · {bill.number}",
    )
    db.flush()
    return bill


def cancel_purchase_order(db, user, order_id):
    write_access(user)
    order = db.scalar(
        select(PurchaseOrder)
        .where(
            PurchaseOrder.id == order_id,
            PurchaseOrder.company_id == user.company_id,
        )
        .with_for_update()
    )
    if not order:
        fail("Purchase order not found.", 404)
    if order.status == "cancelled":
        return order
    if order.status != "open":
        fail("A billed purchase order cannot be cancelled.", 409)
    order.status = "cancelled"
    audit(db, user, "Purchase order cancelled", order.number)
    return order
