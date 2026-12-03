from decimal import Decimal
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
from .models import Invoice, PurchaseOrder, PurchaseOrderBill, Voucher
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
    bill_rows = db.execute(
        select(PurchaseOrderBill, Invoice)
        .join(Invoice, Invoice.id == PurchaseOrderBill.invoice_id)
        .where(PurchaseOrderBill.purchase_order_id == order.id)
        .order_by(PurchaseOrderBill.created_at)
    ).all()
    billed_total = sum((invoice.total for _, invoice in bill_rows), Decimal("0"))
    items = []
    billed = order.billed_quantities or ["0"] * len(order.items)
    for index, item in enumerate(order.items):
        received = Decimal(billed[index]) if index < len(billed) else Decimal("0")
        items.append(
            {
                **item,
                "item_index": index,
                "billed_quantity": str(received),
                "remaining_quantity": str(Decimal(item["quantity"]) - received),
            }
        )
    return {
        "id": order.id,
        "number": order.number,
        "supplier_id": order.supplier_id,
        "supplier": supplier.name,
        "order_date": str(order.order_date),
        "expected_date": str(order.expected_date),
        "items": items,
        "subtotal": str(order.subtotal),
        "tax": str(order.tax),
        "total": str(order.total),
        "status": order.status,
        "invoice_id": invoice.id if invoice else None,
        "invoice_number": invoice.number if invoice else None,
        "billed_total": str(billed_total),
        "bills": [
            {
                "id": linked_invoice.id,
                "number": linked_invoice.number,
                "date": str(linked_invoice.date),
                "total": str(linked_invoice.total),
            }
            for _, linked_invoice in bill_rows
        ],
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
        billed_quantities=["0"] * len(items),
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


def delivery_lines(db, user, order, payload):
    if order.status not in ("open", "partially_billed"):
        fail("Only open or partially billed purchase orders can be billed.", 409)
    if payload.date < order.order_date:
        fail("Bill date cannot be before the purchase order date.")
    if payload.due_date < payload.date:
        fail("Due date cannot be before the bill date.")
    validate_date(db, user, payload.date)
    quantities = [Decimal("0")] * len(order.items)
    for line in payload.items:
        if line.item_index >= len(order.items):
            fail("Select a valid purchase order line.")
        if quantities[line.item_index] != 0:
            fail("Each purchase order line can appear only once per bill.")
        quantity = line.quantity
        remaining = Decimal(order.items[line.item_index]["quantity"]) - Decimal(
            (order.billed_quantities or ["0"] * len(order.items))[line.item_index]
        )
        if quantity > remaining:
            fail("Bill quantity cannot exceed the remaining quantity on the order.")
        quantities[line.item_index] = quantity
    items = [
        ItemInput.model_validate({**item, "quantity": str(quantities[index])})
        for index, item in enumerate(order.items)
        if quantities[index] > 0
    ]
    if not items:
        fail("Enter a quantity for at least one purchase order line.")
    return quantities, items


def create_bill_from_purchase_order(db, user, order_id, payload: PurchaseOrderBillInput, source="manual", expected=None):
    write_access(user)
    db.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"),
        {"key": f"{user.company_id}:{payload.request_key}"},
    )
    prior_bill = db.scalar(
        select(PurchaseOrderBill).where(
            PurchaseOrderBill.company_id == user.company_id,
            PurchaseOrderBill.request_key == payload.request_key,
        )
    )
    if prior_bill:
        if prior_bill.purchase_order_id != order_id:
            fail("This request key belongs to a bill for a different purchase order.", 409)
        prior_invoice = db.scalar(
            select(Invoice).where(Invoice.id == prior_bill.invoice_id)
        )
        submitted = [Decimal("0")] * len(prior_bill.quantities)
        for line in payload.items:
            if line.item_index >= len(submitted):
                fail("This retry does not match the original purchase bill.", 409)
            if submitted[line.item_index] != 0:
                fail("This retry does not match the original purchase bill.", 409)
            submitted[line.item_index] = line.quantity
        if (
            not prior_invoice
            or prior_invoice.date != payload.date
            or prior_invoice.due_date != payload.due_date
            or submitted != [Decimal(value) for value in prior_bill.quantities]
        ):
            fail("This request key belongs to a different purchase bill.", 409)
        return prior_invoice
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
    if db.scalar(
        select(Voucher.id).where(
            Voucher.company_id == user.company_id,
            Voucher.request_key == payload.request_key,
        )
    ):
        fail("This request key has already been used. Start this bill with a new request key.", 409)
    if expected is not None and expected != order.billed_quantities:
        fail("The order changed. Prepare a new delivery draft.", 409)
    quantities, items = delivery_lines(db, user, order, payload)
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
        source=source,
    )
    billed_quantities = list(order.billed_quantities or ["0"] * len(order.items))
    for index, quantity in enumerate(quantities):
        if quantity:
            billed_quantities[index] = str(
                Decimal(billed_quantities[index]) + quantity
            )
    order.billed_quantities = billed_quantities
    complete = all(
        Decimal(order.billed_quantities[index]) >= Decimal(item["quantity"])
        for index, item in enumerate(order.items)
    )
    order.status = "billed" if complete else "partially_billed"
    order.invoice_id = bill.id
    db.add(
        PurchaseOrderBill(
            company_id=user.company_id,
            purchase_order_id=order.id,
            invoice_id=bill.id,
            request_key=payload.request_key,
            quantities=[str(quantity) for quantity in quantities],
        )
    )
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
    if order.status not in ("open", "partially_billed"):
        fail("A fully billed purchase order cannot be cancelled.", 409)
    order.status = "cancelled"
    audit(db, user, "Purchase order cancelled", order.number)
    return order
