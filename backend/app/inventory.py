from datetime import date
from decimal import Decimal

from sqlalchemy import func, select, text

from .accounting import (
    account,
    audit,
    fail,
    money,
    post_voucher,
    validate_date,
    write_access,
)
from .models import (
    Account,
    Product,
    StockBalance,
    StockMovement,
    StockOperation,
    Warehouse,
)
from .schemas import LineInput, StockInput, VoucherInput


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
        company_id=user.company_id, name=name, kind=kind, category=category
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


def move(db, user, record, quantity, value, entry_date, kind, description):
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
    for item in tracked:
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
                )
            )
    return movements, purchase_value, costs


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
        f"{payload.kind} · {product(db, user, payload.product_id).name} · {payload.quantity}",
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
                "unit": item.unit,
                "selling_price": str(item.selling_price),
                "reorder_level": str(item.reorder_level),
                "quantity": str(quantity),
                "value": str(value),
                "low_stock": quantity <= item.reorder_level,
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
