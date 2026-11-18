from datetime import date
from decimal import Decimal

from sqlalchemy import func, select, text

from .accounting import (
    account,
    audit,
    default_cash_flow_category,
    fail,
    money,
    post_voucher,
    validate_date,
    write_access,
)
from .models import (
    Account,
    Invoice,
    InvoiceAdjustment,
    Product,
    StockBalance,
    StockMovement,
    StockOperation,
    Warehouse,
)
from .schemas import (
    InvoiceAdjustmentInput,
    LineInput,
    ProductUpdateInput,
    SalesReturnInput,
    StockInput,
    VoucherInput,
)


def lock_inventory(db, user):
    db.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"),
        {"key": f"inventory:{user.company_id}"},
    )


def product(db, user, product_id):
    record = db.scalar(
        select(Product).where(
            Product.id == product_id, Product.company_id == user.company_id
        )
    )
    if not record:
        fail("Product not found in this company.", 404)
    return record


def product_label(item):
    return f"{item.name} · {item.variant}" if item.variant else item.name


def product_fields(item):
    return {
        "sku": item.sku,
        "name": item.name,
        "variant": item.variant or "",
        "unit": item.unit,
        "reorder_level": str(item.reorder_level),
        "target_stock": str(item.target_stock),
        "selling_price": str(item.selling_price),
    }


def preview_product_update(db, user, product_id, payload):
    write_access(user)
    lock_inventory(db, user)
    item = product(db, user, product_id)
    current = product_fields(item)
    sku = payload.sku.strip().upper()
    name = payload.name.strip()
    variant = (payload.variant if payload.variant is not None else item.variant or "").strip()
    unit = payload.unit.strip()
    if not sku or not name or not unit:
        fail("SKU, product name, and unit are required.")
    target_stock = (
        payload.target_stock
        if payload.target_stock is not None
        else payload.reorder_level
    )
    if target_stock < payload.reorder_level:
        fail("Target stock must be at least the reorder level.")
    duplicate = db.scalar(
        select(Product).where(
            Product.company_id == user.company_id,
            func.lower(Product.sku) == sku.lower(),
            Product.id != item.id,
        )
    )
    if duplicate:
        fail("A product with this SKU already exists.", 409)
    changes = []
    updated = {
        "sku": sku,
        "name": name,
        "variant": variant,
        "unit": unit,
        "reorder_level": str(payload.reorder_level),
        "target_stock": str(target_stock),
        "selling_price": str(payload.selling_price),
    }
    labels = {
        "sku": "SKU",
        "name": "name",
        "variant": "variant",
        "unit": "unit",
        "reorder_level": "reorder level",
        "target_stock": "target stock",
        "selling_price": "selling price",
    }
    for key, value in updated.items():
        if current[key] != value:
            changes.append(
                {"field": labels[key], "before": current[key], "after": value}
            )
    if unit != item.unit:
        has_history = db.scalar(
            select(StockMovement.id)
            .where(
                StockMovement.company_id == user.company_id,
                StockMovement.product_id == item.id,
            )
            .limit(1)
        )
        if has_history:
            fail("A product unit cannot change after stock movements have been recorded.")
    return item, current, updated, changes, target_stock


def update_product_details(db, user, product_id, payload, expected=None):
    item, current, updated, changes, target_stock = preview_product_update(
        db, user, product_id, payload
    )
    if expected and any(current[key] != expected.get(key) for key in current):
        fail(
            "This product changed after the draft was prepared. Review its latest details and try again.",
            409,
        )
    if not changes:
        return item, changes
    sku = updated["sku"]
    item.sku = sku
    item.name = updated["name"]
    item.variant = updated["variant"] or None
    item.unit = updated["unit"]
    item.reorder_level = Decimal(updated["reorder_level"])
    item.target_stock = target_stock
    item.selling_price = Decimal(updated["selling_price"])
    audit(
        db,
        user,
        "Product updated",
        f"{sku} · "
        + " · ".join(
            f"{change['field']}: {change['before']} → {change['after']}"
            for change in changes
        ),
    )
    return item, changes


def warehouse(db, user, warehouse_id):
    record = db.scalar(
        select(Warehouse).where(
            Warehouse.id == warehouse_id, Warehouse.company_id == user.company_id
        )
    )
    if not record:
        fail("Warehouse not found in this company.", 404)
    return record


def control_account(db, user, name, kind, category="general"):
    record = db.scalar(
        select(Account).where(
            Account.company_id == user.company_id,
            func.lower(Account.name) == name.lower(),
        )
    )
    if record:
        if record.kind != kind or record.category != category:
            fail(
                f"The reserved account {name} already exists with an incompatible type or category."
            )
        return record
    record = Account(
        company_id=user.company_id,
        name=name,
        kind=kind,
        category=category,
        cash_flow_category=default_cash_flow_category(kind, category),
    )
    db.add(record)
    db.flush()
    return record


def stock_account(db, user):
    return control_account(db, user, "Inventory Control", "asset", "inventory_control")


def position(db, user, product_id, warehouse_id, entry_date):
    product(db, user, product_id)
    warehouse(db, user, warehouse_id)
    validate_date(db, user, entry_date)
    if entry_date > date.today():
        fail("Stock movements cannot be dated in the future.")
    record = db.scalar(
        select(StockBalance)
        .where(
            StockBalance.product_id == product_id,
            StockBalance.warehouse_id == warehouse_id,
        )
        .with_for_update()
    )
    if not record:
        record = StockBalance(
            product_id=product_id,
            warehouse_id=warehouse_id,
            quantity=Decimal(0),
            value=Decimal(0),
        )
        db.add(record)
        db.flush()
    if record.last_date and entry_date < record.last_date:
        fail(
            f"Stock is already costed through {record.last_date}. Use that date or later; backdated recosting is not supported."
        )
    return record


def move(
    db, user, record, quantity, value, entry_date, kind, description, item_index=None
):
    record.quantity += quantity
    record.value += value
    record.last_date = entry_date
    if record.quantity < 0 or record.value < 0:
        fail("This movement would create negative stock.")
    movement = StockMovement(
        company_id=user.company_id,
        product_id=record.product_id,
        warehouse_id=record.warehouse_id,
        date=entry_date,
        kind=kind,
        invoice_item_index=item_index,
        quantity=quantity,
        value=value,
        balance_quantity=record.quantity,
        balance_value=record.value,
        description=description,
    )
    db.add(movement)
    db.flush()
    return movement


def issue_cost(record, quantity):
    if quantity > record.quantity:
        fail(f"Insufficient stock. Available quantity: {record.quantity}.")
    return (
        record.value
        if quantity == record.quantity
        else money(record.value * quantity / record.quantity)
    )


def invoice_movements(db, user, payload):
    tracked = [item for item in payload.items if item.product_id]
    if any(item.warehouse_id and not item.product_id for item in payload.items):
        fail("A warehouse can only be selected for a tracked product.")
    if not tracked:
        return [], Decimal(0), Decimal(0)
    lock_inventory(db, user)
    movements, purchase_value, costs = [], Decimal(0), Decimal(0)
    for item_index, item in enumerate(payload.items):
        if not item.product_id:
            continue
        if not item.warehouse_id:
            fail("Select a warehouse for each tracked product.")
        record = position(db, user, item.product_id, item.warehouse_id, payload.date)
        if payload.kind == "purchase":
            value = money(item.quantity * item.rate)
            purchase_value += value
            movements.append(
                move(
                    db,
                    user,
                    record,
                    item.quantity,
                    value,
                    payload.date,
                    "purchase",
                    item.description,
                    item_index,
                )
            )
        else:
            value = issue_cost(record, item.quantity)
            costs += value
            movements.append(
                move(
                    db,
                    user,
                    record,
                    -item.quantity,
                    -value,
                    payload.date,
                    "sale",
                    item.description,
                    item_index,
                )
            )
    return movements, purchase_value, costs


def sales_return_preview(db, user, invoice, payload):
    from .accounting import fail, money, validate_date

    if invoice.kind != "sale":
        fail("Sales returns can only be recorded against a sales invoice.")
    validate_date(db, user, payload.date)
    if payload.date < invoice.date:
        fail("Return date cannot be before the invoice date.")
    previous = db.scalars(
        select(InvoiceAdjustment).where(InvoiceAdjustment.invoice_id == invoice.id)
    )
    returned = {}
    for note in previous:
        for item in note.returned_items or []:
            index = item["item_index"]
            totals = returned.setdefault(
                index,
                {"quantity": Decimal(0), "subtotal": Decimal(0), "tax": Decimal(0), "cost_value": Decimal(0)},
            )
            for key in ("quantity", "subtotal", "tax", "cost_value"):
                totals[key] += Decimal(item[key])
    details = []
    subtotal = Decimal(0)
    tax = Decimal(0)
    cost_total = Decimal(0)
    seen = set()
    for request_item in payload.items:
        index = request_item.item_index
        if index in seen or index >= len(invoice.items):
            fail("Choose each invoice line once using a valid line number.")
        seen.add(index)
        original = invoice.items[index]
        if not original.get("product_id") or not original.get("warehouse_id"):
            fail("Only tracked inventory lines can be recorded as physical returns.")
        original_quantity = Decimal(original["quantity"])
        prior_values = returned.get(
            index,
            {"quantity": Decimal(0), "subtotal": Decimal(0), "tax": Decimal(0), "cost_value": Decimal(0)},
        )
        remaining_quantity = original_quantity - prior_values["quantity"]
        if request_item.quantity > remaining_quantity:
            fail(
                f"Only {remaining_quantity} units from invoice line {index + 1} remain eligible for return."
            )
        movement = db.scalar(
            select(StockMovement).where(
                StockMovement.company_id == user.company_id,
                StockMovement.voucher_id == invoice.voucher_id,
                StockMovement.kind == "sale",
                StockMovement.invoice_item_index == index,
            )
        )
        if not movement:
            fail("The original inventory cost for this invoice line is unavailable.")
        is_final_quantity = request_item.quantity == remaining_quantity
        if is_final_quantity:
            item_subtotal = Decimal(original["subtotal"]) - prior_values["subtotal"]
            item_tax = Decimal(original["tax"]) - prior_values["tax"]
            item_cost = abs(movement.value) - prior_values["cost_value"]
        else:
            item_subtotal = money(Decimal(original["rate"]) * request_item.quantity)
            item_tax = money(item_subtotal * Decimal(original["tax_rate"]) / 100)
            item_cost = money(
                abs(movement.value) * request_item.quantity / original_quantity
            )
        if item_subtotal <= 0:
            fail("Returned invoice lines must have a positive value.")
        details.append(
            {
                "item_index": index,
                "quantity": str(request_item.quantity),
                "subtotal": str(item_subtotal),
                "tax": str(item_tax),
                "cost_value": str(item_cost),
            }
        )
        subtotal += item_subtotal
        tax += item_tax
        cost_total += item_cost
    return details, subtotal, tax, cost_total


def post_sales_return(db, user, invoice_id, payload: SalesReturnInput, source="manual"):
    from .accounting import (
        audit,
        fail,
        money,
        post_invoice_adjustment,
        post_voucher,
    )

    write_access(user)
    db.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"),
        {"key": f"{user.company_id}:{payload.request_key}"},
    )
    prior = db.scalar(
        select(InvoiceAdjustment).where(
            InvoiceAdjustment.company_id == user.company_id,
            InvoiceAdjustment.request_key == payload.request_key,
        )
    )
    if prior:
        requested = sorted(
            (item.item_index, item.quantity) for item in payload.items
        )
        recorded = sorted(
            (item["item_index"], Decimal(item["quantity"]))
            for item in prior.returned_items
        )
        if (
            prior.invoice_id != invoice_id
            or prior.date != payload.date
            or prior.reason != payload.reason
            or requested != recorded
        ):
            fail("This request key belongs to a different return.", 409)
        return prior
    invoice = db.scalar(
        select(Invoice)
        .where(Invoice.id == invoice_id, Invoice.company_id == user.company_id)
        .with_for_update()
    )
    if not invoice:
        fail("Invoice not found in this company.", 404)
    lock_inventory(db, user)
    details, subtotal, tax, cost_total = sales_return_preview(
        db, user, invoice, payload
    )
    adjustment = post_invoice_adjustment(
        db,
        user,
        InvoiceAdjustmentInput(
            invoice_id=invoice.id,
            date=payload.date,
            reason=payload.reason,
            subtotal=subtotal,
            tax=tax,
            request_key=payload.request_key,
        ),
        source=source,
    )
    adjustment.returned_items = details
    operation = StockOperation(
        company_id=user.company_id,
        request_key=f"sales-return-{payload.request_key}",
        payload=payload.model_dump(mode="json"),
    )
    db.add(operation)
    db.flush()
    for item in details:
        original = invoice.items[item["item_index"]]
        record = position(
            db,
            user,
            original["product_id"],
            original["warehouse_id"],
            payload.date,
        )
        movement = move(
            db,
            user,
            record,
            Decimal(item["quantity"]),
            Decimal(item["cost_value"]),
            payload.date,
            "sales_return",
            f"Return for {invoice.number}: {payload.reason}"[:500],
            item["item_index"],
        )
        movement.operation_id = operation.id
    if cost_total:
        control = stock_account(db, user)
        cost_account = control_account(db, user, "Cost of Goods Sold", "expense")
        voucher = post_voucher(
            db,
            user,
            VoucherInput(
                kind="journal",
                date=payload.date,
                description=f"Inventory cost restored for {invoice.number}"[:500],
                request_key=f"sales-return-stock-{payload.request_key}",
                lines=[
                    LineInput(account_id=control.id, debit=cost_total),
                    LineInput(account_id=cost_account.id, credit=cost_total),
                ],
            ),
            source=source,
            internal_kind="stock",
            stock_allowed=True,
        )
        operation.voucher_id = voucher.id
        db.flush()
        for item in db.scalars(
            select(StockMovement).where(StockMovement.operation_id == operation.id)
        ):
            item.voucher_id = voucher.id
    audit(
        db,
        user,
        "Sales return recorded",
        f"{invoice.number} · {len(details)} inventory lines · {subtotal + tax}",
    )
    db.flush()
    return adjustment


def purchase_return_preview(db, user, invoice, payload):
    from .accounting import fail, money, validate_date

    if invoice.kind != "purchase":
        fail("Supplier returns can only be recorded against a purchase bill.")
    validate_date(db, user, payload.date)
    if payload.date < invoice.date:
        fail("Return date cannot be before the purchase bill date.")
    if payload.date > date.today():
        fail("Supplier returns cannot be dated in the future.")
    previous = db.scalars(
        select(InvoiceAdjustment).where(InvoiceAdjustment.invoice_id == invoice.id)
    )
    returned = {}
    for note in previous:
        for item in note.returned_items or []:
            index = item["item_index"]
            totals = returned.setdefault(
                index,
                {"quantity": Decimal(0), "subtotal": Decimal(0), "tax": Decimal(0)},
            )
            for key in totals:
                totals[key] += Decimal(item[key])
    positions = {}
    details = []
    subtotal = Decimal(0)
    tax = Decimal(0)
    cost_total = Decimal(0)
    seen = set()
    for request_item in payload.items:
        index = request_item.item_index
        if index in seen or index >= len(invoice.items):
            fail("Choose each purchase bill line once using a valid line number.")
        seen.add(index)
        original = invoice.items[index]
        if not original.get("product_id") or not original.get("warehouse_id"):
            fail("Only tracked inventory lines can be recorded as physical returns.")
        original_quantity = Decimal(original["quantity"])
        prior_values = returned.get(
            index,
            {"quantity": Decimal(0), "subtotal": Decimal(0), "tax": Decimal(0)},
        )
        remaining_quantity = original_quantity - prior_values["quantity"]
        if request_item.quantity > remaining_quantity:
            fail(
                f"Only {remaining_quantity} units from bill line {index + 1} remain eligible for return."
            )
        item_product = product(db, user, original["product_id"])
        item_warehouse = warehouse(db, user, original["warehouse_id"])
        key = (item_product.id, item_warehouse.id)
        if key not in positions:
            record = db.scalar(
                select(StockBalance).where(
                    StockBalance.product_id == item_product.id,
                    StockBalance.warehouse_id == item_warehouse.id,
                )
            )
            if not record:
                fail(f"No stock is available in {item_warehouse.name} for this return.")
            if record.last_date and payload.date < record.last_date:
                fail(
                    f"Stock is already costed through {record.last_date}. Use that date or later; backdated recosting is not supported."
                )
            positions[key] = [record.quantity, record.value, item_warehouse.name]
        available, stock_value, warehouse_name = positions[key]
        if request_item.quantity > available:
            fail(
                f"Only {available} units are available in {warehouse_name} for this supplier return."
            )
        item_cost = (
            stock_value
            if request_item.quantity == available
            else money(stock_value * request_item.quantity / available)
        )
        positions[key][0] -= request_item.quantity
        positions[key][1] -= item_cost
        is_final_quantity = request_item.quantity == remaining_quantity
        if is_final_quantity:
            item_subtotal = Decimal(original["subtotal"]) - prior_values["subtotal"]
            item_tax = Decimal(original["tax"]) - prior_values["tax"]
        else:
            item_subtotal = money(Decimal(original["rate"]) * request_item.quantity)
            item_tax = money(item_subtotal * Decimal(original["tax_rate"]) / 100)
        if item_subtotal <= 0:
            fail("Returned purchase lines must have a positive value.")
        details.append(
            {
                "item_index": index,
                "quantity": str(request_item.quantity),
                "subtotal": str(item_subtotal),
                "tax": str(item_tax),
                "cost_value": str(item_cost),
            }
        )
        subtotal += item_subtotal
        tax += item_tax
        cost_total += item_cost
    return details, subtotal, tax, cost_total


def post_purchase_return(db, user, invoice_id, payload: SalesReturnInput, source="manual"):
    from .accounting import (
        audit,
        fail,
        post_invoice_adjustment,
        post_voucher,
    )

    write_access(user)
    db.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"),
        {"key": f"{user.company_id}:{payload.request_key}"},
    )
    prior = db.scalar(
        select(InvoiceAdjustment).where(
            InvoiceAdjustment.company_id == user.company_id,
            InvoiceAdjustment.request_key == payload.request_key,
        )
    )
    if prior:
        requested = sorted(
            (item.item_index, item.quantity) for item in payload.items
        )
        recorded = sorted(
            (item["item_index"], Decimal(item["quantity"]))
            for item in prior.returned_items
        )
        if (
            prior.invoice_id != invoice_id
            or prior.date != payload.date
            or prior.reason != payload.reason
            or requested != recorded
        ):
            fail("This request key belongs to a different return.", 409)
        return prior
    invoice = db.scalar(
        select(Invoice)
        .where(Invoice.id == invoice_id, Invoice.company_id == user.company_id)
        .with_for_update()
    )
    if not invoice:
        fail("Purchase bill not found in this company.", 404)
    lock_inventory(db, user)
    details, subtotal, tax, cost_total = purchase_return_preview(
        db, user, invoice, payload
    )
    adjustment = post_invoice_adjustment(
        db,
        user,
        InvoiceAdjustmentInput(
            invoice_id=invoice.id,
            date=payload.date,
            reason=payload.reason,
            subtotal=subtotal,
            tax=tax,
            request_key=payload.request_key,
        ),
        source=source,
    )
    adjustment.returned_items = details
    operation = StockOperation(
        company_id=user.company_id,
        request_key=f"purchase-return-{payload.request_key}",
        payload=payload.model_dump(mode="json"),
    )
    db.add(operation)
    db.flush()
    for item in details:
        original = invoice.items[item["item_index"]]
        record = position(
            db,
            user,
            original["product_id"],
            original["warehouse_id"],
            payload.date,
        )
        movement = move(
            db,
            user,
            record,
            -Decimal(item["quantity"]),
            -Decimal(item["cost_value"]),
            payload.date,
            "purchase_return",
            f"Return to supplier for {invoice.number}: {payload.reason}"[:500],
            item["item_index"],
        )
        movement.operation_id = operation.id
    if cost_total:
        control = stock_account(db, user)
        returns_account = control_account(db, user, "Purchase Returns", "income")
        voucher = post_voucher(
            db,
            user,
            VoucherInput(
                kind="journal",
                date=payload.date,
                description=f"Inventory cost removed for {invoice.number}"[:500],
                request_key=f"purchase-return-stock-{payload.request_key}",
                lines=[
                    LineInput(account_id=returns_account.id, debit=cost_total),
                    LineInput(account_id=control.id, credit=cost_total),
                ],
            ),
            source=source,
            internal_kind="stock",
            stock_allowed=True,
        )
        operation.voucher_id = voucher.id
        db.flush()
        for item in db.scalars(
            select(StockMovement).where(StockMovement.operation_id == operation.id)
        ):
            item.voucher_id = voucher.id
    audit(
        db,
        user,
        "Supplier return recorded",
        f"{invoice.number} · {len(details)} inventory lines · {subtotal + tax}",
    )
    db.flush()
    return adjustment


def post_stock(db, user, payload: StockInput, source="manual"):
    write_access(user)
    lock_inventory(db, user)
    existing = db.scalar(
        select(StockOperation).where(
            StockOperation.company_id == user.company_id,
            StockOperation.request_key == payload.request_key,
        )
    )
    if existing:
        if existing.payload != payload.model_dump(mode="json"):
            fail("This request key belongs to another stock operation.", 409)
        return existing
    record = position(db, user, payload.product_id, payload.warehouse_id, payload.date)
    if payload.kind != "transfer" and payload.destination_id:
        fail("A destination warehouse is only used for transfers.")
    if payload.kind in ("opening", "adjustment_in") and payload.unit_cost <= 0:
        fail("Enter a positive unit cost for stock received.")
    if payload.kind == "opening" and record.last_date:
        fail(
            "Opening stock has already been established here. Use an adjustment or purchase."
        )
    control = stock_account(db, user)
    lines, movements = [], []
    if payload.kind in ("opening", "adjustment_in"):
        value = money(payload.quantity * payload.unit_cost)
        if value <= 0:
            fail("Stock value must round to at least ₹0.01.")
        movements.append(
            move(
                db,
                user,
                record,
                payload.quantity,
                value,
                payload.date,
                payload.kind,
                payload.description,
            )
        )
        offset = control_account(
            db,
            user,
            "Capital" if payload.kind == "opening" else "Stock Adjustment Gains",
            "equity" if payload.kind == "opening" else "income",
            "capital" if payload.kind == "opening" else "general",
        )
        lines = [
            LineInput(account_id=control.id, debit=value),
            LineInput(account_id=offset.id, credit=value),
        ]
    else:
        value = issue_cost(record, payload.quantity)
        movements.append(
            move(
                db,
                user,
                record,
                -payload.quantity,
                -value,
                payload.date,
                payload.kind,
                payload.description,
            )
        )
        if payload.kind == "transfer":
            if (
                not payload.destination_id
                or payload.destination_id == payload.warehouse_id
            ):
                fail("Select a different destination warehouse.")
            destination = position(
                db, user, payload.product_id, payload.destination_id, payload.date
            )
            movements.append(
                move(
                    db,
                    user,
                    destination,
                    payload.quantity,
                    value,
                    payload.date,
                    "transfer",
                    payload.description,
                )
            )
        elif value:
            offset = control_account(db, user, "Stock Adjustment Losses", "expense")
            lines = [
                LineInput(account_id=offset.id, debit=value),
                LineInput(account_id=control.id, credit=value),
            ]
    operation = StockOperation(
        company_id=user.company_id,
        request_key=payload.request_key,
        payload=payload.model_dump(mode="json"),
    )
    db.add(operation)
    db.flush()
    if lines:
        voucher = post_voucher(
            db,
            user,
            VoucherInput(
                kind="journal",
                date=payload.date,
                description=payload.description,
                lines=lines,
                request_key=f"stock-{operation.id}",
            ),
            source=source,
            internal_kind="stock",
            stock_allowed=True,
        )
        operation.voucher_id = voucher.id
    for movement in movements:
        movement.operation_id = operation.id
        movement.voucher_id = operation.voucher_id
    audit(
        db,
        user,
        "Stock movement posted",
        f"{payload.kind} · {product_label(product(db, user, payload.product_id))} · {payload.quantity}",
    )
    db.flush()
    return operation


def snapshot(db, user):
    products = list(
        db.scalars(
            select(Product)
            .where(Product.company_id == user.company_id)
            .order_by(Product.name)
        )
    )
    warehouses = list(
        db.scalars(
            select(Warehouse)
            .where(Warehouse.company_id == user.company_id)
            .order_by(Warehouse.name)
        )
    )
    positions = list(
        db.scalars(
            select(StockBalance)
            .join(Product, StockBalance.product_id == Product.id)
            .where(Product.company_id == user.company_id)
        )
    )
    products_with_history = set(
        db.scalars(
            select(StockMovement.product_id)
            .where(StockMovement.company_id == user.company_id)
            .distinct()
        )
    )
    records = []
    for item in products:
        rows = [x for x in positions if x.product_id == item.id]
        quantity = sum((x.quantity for x in rows), Decimal(0))
        value = sum((x.value for x in rows), Decimal(0))
        records.append(
            {
                "id": item.id,
                "sku": item.sku,
                "name": item.name,
                "display_name": product_label(item),
                "variant": item.variant or "",
                "unit": item.unit,
                "selling_price": str(item.selling_price),
                "reorder_level": str(item.reorder_level),
                "target_stock": str(item.target_stock),
                "unit_locked": item.id in products_with_history,
                "quantity": str(quantity),
                "value": str(value),
                "low_stock": quantity <= item.reorder_level,
                "suggested_order": str(max(item.target_stock - quantity, 0)),
                "positions": [
                    {
                        "warehouse_id": x.warehouse_id,
                        "quantity": str(x.quantity),
                        "value": str(x.value),
                        "average_cost": str(money(x.value / x.quantity))
                        if x.quantity
                        else "0.00",
                    }
                    for x in rows
                ],
            }
        )
    return {
        "products": records,
        "warehouses": [{"id": x.id, "name": x.name} for x in warehouses],
        "total_value": str(sum((x.value for x in positions), Decimal(0))),
        "low_stock_count": sum(x["low_stock"] for x in records),
    }


def ledger(db, user, product_id):
    product(db, user, product_id)
    names = {
        x.id: x.name
        for x in db.scalars(
            select(Warehouse).where(Warehouse.company_id == user.company_id)
        )
    }
    rows = db.scalars(
        select(StockMovement)
        .where(
            StockMovement.company_id == user.company_id,
            StockMovement.product_id == product_id,
        )
        .order_by(StockMovement.date.desc(), StockMovement.created_at.desc())
        .limit(500)
    )
    return [
        {
            "id": x.id,
            "date": str(x.date),
            "warehouse": names[x.warehouse_id],
            "kind": x.kind,
            "quantity": str(x.quantity),
            "value": str(x.value),
            "balance_quantity": str(x.balance_quantity),
            "balance_value": str(x.balance_value),
            "description": x.description,
        }
        for x in rows
    ]
