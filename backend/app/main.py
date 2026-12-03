import csv
import io
import os
import time
from contextlib import asynccontextmanager
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from fastapi import (
    Cookie,
    Depends,
    FastAPI,
    File,
    Form,
    HTTPException,
    Request,
    Response,
    UploadFile,
)
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pypdf import PdfReader
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from .accounting import (
    account_ledger,
    aging_report,
    account,
    audit,
    balances,
    cash_book,
    cash_flow_statement,
    cash_forecast,
    compare_periods,
    default_cash_flow_category,
    fail,
    invoice_list,
    post_invoice,
    post_invoice_adjustment,
    post_voucher,
    report,
    reverse_voucher,
    seed_accounts,
    seed_demo,
    serialize_voucher,
    settle_invoice,
    settle_batch,
    write_access,
)
from .assistant import (
    confirm,
    draft_view,
    extract_pdf_ocr,
    message_view,
    provider_mode,
    respond,
)
from .auth import current_user, digest, owner, password_hash, password_matches, sign_in
from .database import Base, engine, get_db
from .inventory import ledger as stock_ledger
from .inventory import (
    post_purchase_return,
    post_sales_return,
    post_stock,
    product_label,
    snapshot,
    update_product_details,
)
from .models import (
    Account,
    Audit,
    ChatMessage,
    Company,
    CostCentre,
    Budget,
    Draft,
    Entry,
    Invoice,
    LoginSession,
    Product,
    Usage,
    User,
    Voucher,
    Warehouse,
)
from .purchasing import (
    cancel_purchase_order,
    create_bill_from_purchase_order,
    create_purchase_order,
    list_purchase_orders,
    purchase_order_view,
)
from .reconciliation import (
    import_statement,
    match_transaction,
    record_statement_transaction,
    reconciliation_view,
    unmatch_transaction,
)
from .schemas import (
    AccountInput,
    AccountUpdate,
    CashFlowCategoryInput,
    BatchSettleInput,
    ChatInput,
    CompanySettingsInput,
    CostCentreInput,
    BudgetInput,
    InvoiceInput,
    InvoiceAdjustmentInput,
    LockInput,
    Login,
    MemberInput,
    MemberUpdate,
    PasswordChange,
    ProductInput,
    ProductUpdateInput,
    PurchaseOrderBillInput,
    PurchaseOrderInput,
    ReconciliationMatch,
    RecordStatementInput,
    SettleInput,
    Setup,
    StockInput,
    SalesReturnInput,
    PurchaseReturnInput,
    VoucherInput,
    WarehouseInput,
)


@asynccontextmanager
async def lifespan(app):
    yield


app = FastAPI(title="Audit API", version="0.1.0", lifespan=lifespan)
attempts = {}


@app.middleware("http")
async def protect_origin(request: Request, call_next):
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        origin = request.headers.get("origin")
        allowed = os.getenv(
            "ALLOWED_ORIGINS",
            "http://127.0.0.1:5173,http://localhost:5173,http://127.0.0.1:8000,http://localhost:8000",
        ).split(",")
        if origin and origin not in allowed:
            return JSONResponse(
                {"detail": "This origin is not allowed."}, status_code=403
            )
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "same-origin"
    response.headers["X-Frame-Options"] = "DENY"
    if request.url.path.startswith("/api"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(IntegrityError)
async def conflict_handler(request, exc):
    return JSONResponse(
        {
            "detail": "This record already exists or conflicts with another request. Refresh and try again."
        },
        status_code=409,
    )


def limited(request, action):
    key = (request.client.host if request.client else "local", action)
    now = time.monotonic()
    recent = [x for x in attempts.get(key, []) if now - x < 60]
    if len(recent) >= 12:
        fail("Too many attempts. Please wait a minute.", 429)
    attempts[key] = recent + [now]


def identity(db, user):
    company = db.get(Company, user.company_id)
    return {
        "user": {
            "id": user.id,
            "name": user.name,
            "email": user.email,
            "role": user.role,
        },
        "company": {
            "id": company.id,
            "name": company.name,
            "currency": company.currency,
            "demo": company.demo,
            "financial_year_start": str(company.financial_year_start),
            "locked_through": str(company.locked_through)
            if company.locked_through
            else None,
        },
        "assistant_mode": provider_mode(),
    }


@app.get("/api/health")
def health(db=Depends(get_db)):
    db.execute(select(1))
    return {"status": "ok", "application": "Audit"}


@app.post("/api/auth/setup")
def setup(payload: Setup, request: Request, response: Response, db=Depends(get_db)):
    limited(request, "auth")
    email = payload.email.strip().lower()
    if db.scalar(select(User).where(User.email == email)):
        fail("That email already has an account. Please sign in.", 409)
    today = date.today()
    start = date(today.year if today.month >= 4 else today.year - 1, 4, 1)
    company = Company(
        name=payload.company.strip(), financial_year_start=start, demo=payload.demo
    )
    db.add(company)
    db.flush()
    db.add(Warehouse(company_id=company.id, name="Main warehouse"))
    user = User(
        company_id=company.id,
        name=payload.name.strip(),
        email=email,
        password_hash=password_hash(payload.password),
        role="owner",
    )
    db.add(user)
    db.flush()
    seed_accounts(db, company.id)
    if payload.demo:
        seed_demo(db, user)
    audit(db, user, "Company created", company.name)
    sign_in(db, user, response)
    db.commit()
    return identity(db, user)


@app.post("/api/auth/login")
def login(payload: Login, request: Request, response: Response, db=Depends(get_db)):
    limited(request, "auth")
    user = db.scalar(select(User).where(User.email == payload.email.strip().lower()))
    if (
        not user
        or not user.is_active
        or not password_matches(user.password_hash, payload.password)
    ):
        fail("Email or password is incorrect.", 401)
    sign_in(db, user, response)
    db.commit()
    return identity(db, user)


@app.post("/api/auth/logout")
def logout(request: Request, response: Response, db=Depends(get_db)):
    token = request.cookies.get("audit_session")
    session = db.get(LoginSession, digest(token)) if token else None
    if session:
        db.delete(session)
        db.commit()
    response.delete_cookie("audit_session", path="/")
    return {"ok": True}


@app.get("/api/me")
def me(user=Depends(current_user), db=Depends(get_db)):
    return identity(db, user)


@app.get("/api/accounts")
def accounts(user=Depends(current_user), db=Depends(get_db)):
    return balances(db, user)


@app.get("/api/cost-centres")
def cost_centres(user=Depends(current_user), db=Depends(get_db)):
    return [
        {"id": row.id, "name": row.name, "active": row.active}
        for row in db.scalars(
            select(CostCentre)
            .where(CostCentre.company_id == user.company_id)
            .order_by(CostCentre.name)
        )
    ]


@app.post("/api/cost-centres")
def create_cost_centre(
    payload: CostCentreInput,
    user=Depends(current_user),
    db=Depends(get_db),
):
    write_access(user)
    centre = CostCentre(company_id=user.company_id, name=payload.name.strip())
    db.add(centre)
    audit(db, user, "Cost centre created", centre.name)
    db.commit()
    return {"id": centre.id, "name": centre.name, "active": centre.active}


@app.get("/api/budgets")
def budgets(user=Depends(current_user), db=Depends(get_db)):
    rows = db.execute(
        select(Budget, Account.name)
        .join(Account, Account.id == Budget.account_id)
        .where(Budget.company_id == user.company_id)
        .order_by(Budget.period_start.desc(), Account.name)
    ).all()
    return [{"id": budget.id, "account_id": budget.account_id, "account": name, "period_start": str(budget.period_start), "period_end": str(budget.period_end), "amount": str(budget.amount)} for budget, name in rows]


@app.post("/api/budgets")
def create_budget(payload: BudgetInput, user=Depends(current_user), db=Depends(get_db)):
    write_access(user)
    if payload.period_start > payload.period_end:
        fail("Budget start date must be on or before its end date.")
    account(db, user, payload.account_id)
    budget = Budget(company_id=user.company_id, account_id=payload.account_id, period_start=payload.period_start, period_end=payload.period_end, amount=payload.amount)
    db.add(budget)
    audit(db, user, "Budget created", f"{payload.period_start} to {payload.period_end} · {payload.amount}")
    db.commit()
    return {"id": budget.id}


@app.post("/api/accounts")
def create_account(
    payload: AccountInput, user=Depends(current_user), db=Depends(get_db)
):
    write_access(user)
    expected = {
        "bank": "asset",
        "cash": "asset",
        "customer": "asset",
        "supplier": "liability",
        "capital": "equity",
    }
    if payload.category in expected and payload.kind != expected[payload.category]:
        fail(
            f"{payload.category.title()} accounts must have type {expected[payload.category]}."
        )
    if payload.category in ("cash", "bank") and payload.cash_flow_category:
        fail("Cash and bank accounts are included automatically in the cash-flow reconciliation.")
    if not payload.name.strip():
        fail("Account name is required.")
    if db.scalar(
        select(Account).where(
            Account.company_id == user.company_id,
            func.lower(Account.name) == payload.name.strip().lower(),
        )
    ):
        fail("An account with that name already exists.", 409)
    values = payload.model_dump()
    if "cash_flow_category" not in payload.model_fields_set:
        values["cash_flow_category"] = default_cash_flow_category(
            payload.kind, payload.category
        )
    values["name"] = payload.name.strip()
    entry = Account(company_id=user.company_id, **values)
    db.add(entry)
    audit(db, user, "Account created", entry.name)
    db.commit()
    return {"id": entry.id}


@app.post("/api/accounts/{account_id}")
def update_account(
    account_id: str,
    payload: AccountUpdate,
    user=Depends(current_user),
    db=Depends(get_db),
):
    write_access(user)
    entry = account(db, user, account_id)
    values = payload.model_dump()
    next_name = payload.name.strip()
    if not next_name:
        fail("Account name is required.")
    duplicate = db.scalar(
        select(Account).where(
            Account.company_id == user.company_id,
            func.lower(Account.name) == next_name.lower(),
            Account.id != entry.id,
        )
    )
    if duplicate:
        fail("An account with that name already exists.", 409)
    reserved_names = {
        "capital",
        "cost of goods sold",
        "input tax",
        "inventory control",
        "output tax",
        "purchase returns",
        "purchases",
        "sales",
        "sales returns",
        "stock adjustment gains",
        "stock adjustment losses",
    }
    if entry.name.strip().lower() in reserved_names and next_name.lower() != entry.name.strip().lower():
        fail("This account name is reserved for an accounting workflow and cannot be changed.")
    structure_changed = payload.kind != entry.kind or payload.category != entry.category
    if entry.category == "inventory_control" and structure_changed:
        fail("Inventory Control is reserved for tracked inventory accounting.")
    if payload.category == "inventory_control" and entry.category != "inventory_control":
        fail("Inventory Control is reserved for tracked inventory accounting.")
    if structure_changed:
        has_entries = db.scalar(
            select(Entry.id)
            .join(Voucher, Voucher.id == Entry.voucher_id)
            .where(
                Entry.account_id == entry.id,
                Voucher.company_id == user.company_id,
            )
            .limit(1)
        )
        if has_entries:
            fail("An account's type and category cannot change after it has posted entries.")
    expected = {
        "bank": "asset",
        "cash": "asset",
        "customer": "asset",
        "supplier": "liability",
        "capital": "equity",
        "inventory_control": "asset",
    }
    if payload.category in expected and payload.kind != expected[payload.category]:
        fail(f"{payload.category.replace('_', ' ').title()} accounts must have type {expected[payload.category]}.")
    if payload.category in ("cash", "bank") and payload.cash_flow_category:
        fail("Cash and bank accounts are included automatically in the cash-flow reconciliation.")
    entry.name = next_name
    entry.kind = payload.kind
    entry.category = payload.category
    entry.cash_flow_category = payload.cash_flow_category
    entry.email = payload.email
    audit(db, user, "Account updated", f"{entry.name} · {entry.kind} · {entry.category}")
    db.commit()
    return {"id": entry.id}


@app.post("/api/accounts/{account_id}/cash-flow-category")
def set_cash_flow_category(
    account_id: str,
    payload: CashFlowCategoryInput,
    user=Depends(current_user),
    db=Depends(get_db),
):
    write_access(user)
    entry = account(db, user, account_id)
    if entry.category in ("cash", "bank"):
        fail("Cash and bank accounts are included automatically in the cash-flow reconciliation.")
    entry.cash_flow_category = payload.category
    audit(
        db,
        user,
        "Cash-flow category updated",
        f"{entry.name} · {payload.category or 'Unclassified'}",
    )
    db.commit()
    return {"id": entry.id, "cash_flow_category": entry.cash_flow_category}


@app.get("/api/accounts/{account_id}/ledger")
def ledger(
    account_id: str,
    start: date | None = None,
    end: date | None = None,
    user=Depends(current_user),
    db=Depends(get_db),
):
    return account_ledger(db, user, account_id, start, end)


@app.get("/api/accounts/{account_id}/ledger/export")
def export_ledger(
    account_id: str,
    start: date | None = None,
    end: date | None = None,
    user=Depends(current_user),
    db=Depends(get_db),
):
    data = ledger(account_id, start, end, user, db)
    output = io.StringIO()
    writer = csv.writer(output)

    def safe(value):
        text_value = str(value)
        if text_value.startswith(("=", "+", "-", "@", "\t", "\r", "\n")):
            return "'" + text_value
        return text_value

    writer.writerow([safe(data["name"]), "Account ledger"])
    writer.writerow(["Opening balance", data["opening"]])
    writer.writerow(["Date", "Entry", "Description", "Debit", "Credit", "Balance"])
    for row in data["rows"]:
        writer.writerow(
            [
                safe(row["date"]),
                safe(row["number"]),
                safe(row["description"]),
                row["debit"],
                row["credit"],
                row["balance"],
            ]
        )
    writer.writerow(["Closing balance", data["closing"]])
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={
            "Content-Disposition": 'attachment; filename="audit-account-ledger.csv"'
        },
    )


@app.get("/api/vouchers")
def vouchers(user=Depends(current_user), db=Depends(get_db)):
    records = db.scalars(
        select(Voucher)
        .where(Voucher.company_id == user.company_id)
        .order_by(Voucher.date.desc(), Voucher.created_at.desc())
        .limit(500)
    )
    return [serialize_voucher(db, user, x) for x in records]


@app.post("/api/vouchers")
def create_voucher(
    payload: VoucherInput, user=Depends(current_user), db=Depends(get_db)
):
    voucher = post_voucher(db, user, payload)
    db.commit()
    return serialize_voucher(db, user, voucher)


@app.post("/api/vouchers/{voucher_id}/reverse")
def reverse(
    voucher_id: str, reversal_date: date, user=Depends(current_user), db=Depends(get_db)
):
    voucher = reverse_voucher(db, user, voucher_id, reversal_date)
    db.commit()
    return {"id": voucher.id}


@app.get("/api/invoices")
def invoices(user=Depends(current_user), db=Depends(get_db)):
    return invoice_list(db, user)


@app.get("/api/purchase-orders")
def purchase_orders(user=Depends(current_user), db=Depends(get_db)):
    return list_purchase_orders(db, user)


@app.post("/api/purchase-orders")
def create_purchase_order_route(
    payload: PurchaseOrderInput, user=Depends(current_user), db=Depends(get_db)
):
    order = create_purchase_order(db, user, payload)
    db.commit()
    return purchase_order_view(db, user, order)


@app.post("/api/purchase-orders/{order_id}/bill")
def create_purchase_bill_from_order(
    order_id: str,
    payload: PurchaseOrderBillInput,
    user=Depends(current_user),
    db=Depends(get_db),
):
    bill = create_bill_from_purchase_order(db, user, order_id, payload)
    db.commit()
    return {"id": bill.id, "number": bill.number}


@app.post("/api/purchase-orders/{order_id}/cancel")
def cancel_purchase_order_route(
    order_id: str, user=Depends(current_user), db=Depends(get_db)
):
    order = cancel_purchase_order(db, user, order_id)
    db.commit()
    return purchase_order_view(db, user, order)


@app.get("/api/inventory")
def inventory(user=Depends(current_user), db=Depends(get_db)):
    return snapshot(db, user)


@app.post("/api/inventory/products")
def create_product(
    payload: ProductInput, user=Depends(current_user), db=Depends(get_db)
):
    write_access(user)
    sku = payload.sku.strip().upper()
    target_stock = (
        payload.target_stock
        if payload.target_stock is not None
        else payload.reorder_level
    )
    if target_stock < payload.reorder_level:
        fail("Target stock must be at least the reorder level.")
    if db.scalar(
        select(Product).where(
            Product.company_id == user.company_id,
            func.lower(Product.sku) == sku.lower(),
        )
    ):
        fail("A product with this SKU already exists.", 409)
    item = Product(
        company_id=user.company_id,
        sku=sku,
        name=payload.name.strip(),
        variant=(payload.variant or "").strip() or None,
        unit=payload.unit.strip(),
        reorder_level=payload.reorder_level,
        target_stock=target_stock,
        selling_price=payload.selling_price,
    )
    db.add(item)
    audit(db, user, "Product created", f"{sku} · {product_label(item)}")
    db.commit()
    return {"id": item.id}


@app.post("/api/inventory/products/{product_id}")
def update_product(
    product_id: str,
    payload: ProductUpdateInput,
    user=Depends(current_user),
    db=Depends(get_db),
):
    item, _ = update_product_details(db, user, product_id, payload)
    db.commit()
    return {"id": item.id}


@app.post("/api/inventory/warehouses")
def create_warehouse(
    payload: WarehouseInput, user=Depends(current_user), db=Depends(get_db)
):
    write_access(user)
    name = payload.name.strip()
    if db.scalar(
        select(Warehouse).where(
            Warehouse.company_id == user.company_id,
            func.lower(Warehouse.name) == name.lower(),
        )
    ):
        fail("A warehouse with this name already exists.", 409)
    item = Warehouse(company_id=user.company_id, name=name)
    db.add(item)
    audit(db, user, "Warehouse created", name)
    db.commit()
    return {"id": item.id}


@app.post("/api/inventory/movements")
def stock_movement(payload: StockInput, user=Depends(current_user), db=Depends(get_db)):
    result = post_stock(db, user, payload)
    db.commit()
    return {"id": result.id, "voucher_id": result.voucher_id}


@app.get("/api/inventory/products/{product_id}/ledger")
def product_ledger(product_id: str, user=Depends(current_user), db=Depends(get_db)):
    return stock_ledger(db, user, product_id)


@app.get("/api/reconciliation")
def bank_reconciliation(
    account_id: str, user=Depends(current_user), db=Depends(get_db)
):
    return reconciliation_view(db, user, account_id)


@app.post("/api/reconciliation/import")
async def import_bank_statement(
    account_id: str = Form(...),
    file: UploadFile = File(...),
    user=Depends(current_user),
    db=Depends(get_db),
):
    result = import_statement(db, user, account_id, file.filename, await file.read())
    db.commit()
    return result


@app.post("/api/reconciliation/{line_id}/match")
def match_bank_transaction(
    line_id: str,
    payload: ReconciliationMatch,
    user=Depends(current_user),
    db=Depends(get_db),
):
    line = match_transaction(db, user, line_id, payload.entry_id)
    db.commit()
    return {"id": line.id, "status": line.status}


@app.post("/api/reconciliation/{line_id}/record")
def record_bank_transaction(
    line_id: str,
    payload: RecordStatementInput,
    user=Depends(current_user),
    db=Depends(get_db),
):
    voucher = record_statement_transaction(db, user, line_id, payload)
    db.commit()
    return {
        "id": line_id,
        "status": "matched",
        "voucher_id": voucher.id,
        "voucher_number": voucher.number,
    }


@app.post("/api/reconciliation/{line_id}/unmatch")
def unmatch_bank_transaction(
    line_id: str, user=Depends(current_user), db=Depends(get_db)
):
    line = unmatch_transaction(db, user, line_id)
    db.commit()
    return {"id": line.id, "status": line.status}


@app.post("/api/invoices")
def create_invoice(
    payload: InvoiceInput, user=Depends(current_user), db=Depends(get_db)
):
    invoice = post_invoice(db, user, payload)
    db.commit()
    return {"id": invoice.id, "number": invoice.number}


@app.post("/api/invoices/{invoice_id}/adjustments")
def adjust_invoice(
    invoice_id: str,
    payload: InvoiceAdjustmentInput,
    user=Depends(current_user),
    db=Depends(get_db),
):
    if payload.invoice_id != invoice_id:
        fail("Adjustment invoice does not match the request path.")
    adjustment = post_invoice_adjustment(db, user, payload)
    db.commit()
    return {
        "id": adjustment.id,
        "number": adjustment.number,
        "voucher_id": adjustment.voucher_id,
        "total": str(adjustment.total),
    }


@app.post("/api/invoices/{invoice_id}/returns")
def return_sales_invoice(
    invoice_id: str,
    payload: SalesReturnInput,
    user=Depends(current_user),
    db=Depends(get_db),
):
    if payload.invoice_id != invoice_id:
        fail("Return invoice does not match the request path.")
    adjustment = post_sales_return(db, user, invoice_id, payload)
    db.commit()
    return {
        "id": adjustment.id,
        "number": adjustment.number,
        "voucher_id": adjustment.voucher_id,
        "total": str(adjustment.total),
        "returned_items": adjustment.returned_items,
    }


@app.post("/api/invoices/{invoice_id}/purchase-returns")
def return_purchase_invoice(
    invoice_id: str,
    payload: PurchaseReturnInput,
    user=Depends(current_user),
    db=Depends(get_db),
):
    if payload.invoice_id != invoice_id:
        fail("Return purchase bill does not match the request path.")
    adjustment = post_purchase_return(db, user, invoice_id, payload)
    db.commit()
    return {
        "id": adjustment.id,
        "number": adjustment.number,
        "voucher_id": adjustment.voucher_id,
        "total": str(adjustment.total),
        "returned_items": adjustment.returned_items,
    }


@app.post("/api/invoices/{invoice_id}/settle")
def settle(
    invoice_id: str,
    payload: SettleInput,
    user=Depends(current_user),
    db=Depends(get_db),
):
    voucher = settle_invoice(db, user, invoice_id, payload)
    db.commit()
    return {"id": voucher.id}


@app.post("/api/settlements/batch")
def batch_settlement(
    payload: BatchSettleInput,
    user=Depends(current_user),
    db=Depends(get_db),
):
    voucher = settle_batch(db, user, payload)
    db.commit()
    return {"id": voucher.id, "number": voucher.number}


@app.get("/api/reports")
def reports(
    start: date | None = None,
    end: date | None = None,
    user=Depends(current_user),
    db=Depends(get_db),
):
    return report(db, user, start, end)


@app.get("/api/reports/comparison")
def report_comparison(
    start: date,
    end: date,
    user=Depends(current_user),
    db=Depends(get_db),
):
    return compare_periods(db, user, start, end)


@app.get("/api/reports/aging")
def invoice_aging(
    kind: str = "sale",
    as_of: date | None = None,
    user=Depends(current_user),
    db=Depends(get_db),
):
    return aging_report(db, user, as_of or date.today(), kind)


@app.get("/api/reports/tax-summary")
def reports_tax_summary(
    start: date | None = None,
    end: date | None = None,
    user=Depends(current_user),
    db=Depends(get_db),
):
    if start and end and start > end:
        fail("The report start date must be on or before its end date.")
    filters = [Invoice.company_id == user.company_id]
    if start:
        filters.append(Invoice.date >= start)
    if end:
        filters.append(Invoice.date <= end)
    rows = {}
    invoices = list(db.scalars(select(Invoice).where(*filters)))
    for invoice in invoices:
        direction = "output" if invoice.kind == "sale" else "input"
        for item in invoice.items or []:
            rate = Decimal(str(item.get("tax_rate", 0)))
            tax = Decimal(str(item.get("tax", 0)))
            key = (direction, rate)
            bucket = rows.setdefault(key, {"direction": direction, "rate": rate, "taxable": Decimal(0), "tax": Decimal(0), "documents": 0})
            bucket["taxable"] += Decimal(str(item.get("subtotal", 0)))
            bucket["tax"] += tax
            bucket["documents"] += 1
    result = sorted(rows.values(), key=lambda row: (row["direction"], row["rate"]))
    output_tax = sum((row["tax"] for row in result if row["direction"] == "output"), Decimal(0))
    input_tax = sum((row["tax"] for row in result if row["direction"] == "input"), Decimal(0))
    return {
        "start": str(start) if start else None,
        "end": str(end) if end else None,
        "rows": [{**row, "rate": str(row["rate"]), "taxable": str(row["taxable"]), "tax": str(row["tax"])} for row in result],
        "output_tax": str(output_tax),
        "input_tax": str(input_tax),
        "net_tax": str(output_tax - input_tax),
        "invoice_count": len(invoices),
        "note": "Management summary from posted invoice lines. It is not a GST return, e-invoice, or statutory filing.",
    }


@app.get("/api/reports/tax-summary/export")
def export_tax_summary(
    start: date | None = None,
    end: date | None = None,
    user=Depends(current_user),
    db=Depends(get_db),
):
    data = reports_tax_summary(start, end, user, db)
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Direction", "Rate", "Taxable value", "Tax", "Invoice lines"])
    for row in data["rows"]:
        writer.writerow([row["direction"], row["rate"], row["taxable"], row["tax"], row["documents"]])
    writer.writerow([])
    writer.writerow(["Output tax", data["output_tax"]])
    writer.writerow(["Input tax", data["input_tax"]])
    writer.writerow(["Net tax position", data["net_tax"]])
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="audit-tax-summary.csv"'},
    )


@app.get("/api/reports/cost-centres")
def reports_cost_centres(
    start: date | None = None,
    end: date | None = None,
    user=Depends(current_user),
    db=Depends(get_db),
):
    filters = [Voucher.company_id == user.company_id, Entry.cost_centre_id.is_not(None)]
    if start:
        filters.append(Voucher.date >= start)
    if end:
        filters.append(Voucher.date <= end)
    rows = db.execute(
        select(CostCentre.name, func.coalesce(func.sum(Entry.debit), 0), func.coalesce(func.sum(Entry.credit), 0), func.count(func.distinct(Voucher.id)))
        .join(Entry, Entry.cost_centre_id == CostCentre.id)
        .join(Voucher, Voucher.id == Entry.voucher_id)
        .where(*filters)
        .group_by(CostCentre.id, CostCentre.name)
        .order_by(CostCentre.name)
    ).all()
    return {
        "start": str(start) if start else None,
        "end": str(end) if end else None,
        "rows": [{"name": name, "debit": str(debit), "credit": str(credit), "net": str(debit - credit), "vouchers": vouchers} for name, debit, credit, vouchers in rows],
        "note": "Totals include only voucher lines explicitly allocated to a cost centre.",
    }


@app.get("/api/reports/budgets")
def reports_budgets(user=Depends(current_user), db=Depends(get_db)):
    budgets = list(db.scalars(select(Budget).where(Budget.company_id == user.company_id).order_by(Budget.period_start.desc())))
    result = []
    for budget in budgets:
        actual = db.scalar(
            select(func.coalesce(func.sum(Entry.debit), 0))
            .join(Voucher, Voucher.id == Entry.voucher_id)
            .where(Entry.account_id == budget.account_id, Voucher.company_id == user.company_id, Voucher.date >= budget.period_start, Voucher.date <= budget.period_end)
        ) or Decimal(0)
        name = db.scalar(select(Account.name).where(Account.id == budget.account_id))
        result.append({"id": budget.id, "account": name, "period_start": str(budget.period_start), "period_end": str(budget.period_end), "budget": str(budget.amount), "actual": str(actual), "variance": str(budget.amount - actual)})
    return result


@app.get("/api/reports/budgets/export")
def export_budgets(user=Depends(current_user), db=Depends(get_db)):
    data = reports_budgets(user, db)
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Account", "Period start", "Period end", "Budget", "Actual", "Variance"])
    for row in data:
        writer.writerow([row["account"], row["period_start"], row["period_end"], row["budget"], row["actual"], row["variance"]])
    return StreamingResponse(iter([output.getvalue()]), media_type="text/csv", headers={"Content-Disposition": 'attachment; filename="audit-budgets.csv"'})


@app.get("/api/reports/cash-book")
def reports_cash_book(
    start: date | None = None,
    end: date | None = None,
    user=Depends(current_user),
    db=Depends(get_db),
):
    return cash_book(db, user, start, end)


@app.get("/api/reports/cash-flow")
def reports_cash_flow(
    start: date | None = None,
    end: date | None = None,
    user=Depends(current_user),
    db=Depends(get_db),
):
    return cash_flow_statement(db, user, start, end)


@app.get("/api/reports/cash-flow/export")
def export_cash_flow(
    start: date | None = None,
    end: date | None = None,
    user=Depends(current_user),
    db=Depends(get_db),
):
    data = cash_flow_statement(db, user, start, end)
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Audit", "Cash flow statement"])
    writer.writerow(["From", data["start"] or "Beginning", "To", data["end"] or "Latest"])
    writer.writerow(["Opening cash and bank", data["opening_cash"]])
    writer.writerow(["Closing cash and bank", data["closing_cash"]])
    writer.writerow(["Net cash movement", data["net_change"]])
    writer.writerow([])
    writer.writerow(["Activity", "Counterpart account", "Receipts", "Payments", "Net"])
    for category, section in data["sections"].items():
        for item in section["rows"]:
            writer.writerow([category.title(), item["account"], item["receipts"], item["payments"], item["net"]])
    for item in data["unclassified"]["rows"]:
        writer.writerow(["Unclassified", item["account"], item["receipts"], item["payments"], item["net"]])
    writer.writerow(["Reconciliation difference", data["reconciliation_difference"]])
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="audit-cash-flow.csv"'},
    )


@app.get("/api/reports/cash-book/export")
def export_cash_book(
    start: date | None = None,
    end: date | None = None,
    user=Depends(current_user),
    db=Depends(get_db),
):
    result = cash_book(db, user, start, end)
    output = io.StringIO()
    writer = csv.writer(output)

    def safe(value):
        text_value = str(value)
        if text_value.startswith(("=", "+", "-", "@", "\t", "\r", "\n")):
            return "'" + text_value
        return text_value

    writer.writerow(["Cash and bank book", "Audit"])
    writer.writerow(["From", safe(start or "Beginning"), "To", safe(end or "Latest")])
    writer.writerow(["Opening balance", result["opening"]])
    writer.writerow(["Total received", result["receipts"]])
    writer.writerow(["Total paid", result["payments"]])
    writer.writerow(["Closing balance", result["closing"]])
    writer.writerow(
        ["Ledger", "Date", "Entry", "Description", "Counterpart", "Received", "Paid", "Running balance"]
    )
    for row in result["rows"]:
        writer.writerow(
            [
                safe(row["account"]),
                safe(row["date"]),
                safe(row["number"]),
                safe(row["description"]),
                safe(row["counterpart"]),
                row["received"],
                row["paid"],
                row["balance"],
            ]
        )
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={
            "Content-Disposition": 'attachment; filename="audit-cash-book.csv"'
        },
    )


@app.get("/api/reports/cash-forecast")
def invoice_cash_forecast(user=Depends(current_user), db=Depends(get_db)):
    return cash_forecast(db, user)


@app.get("/api/reports/export")
def export(
    start: date | None = None,
    end: date | None = None,
    user=Depends(current_user),
    db=Depends(get_db),
):
    result = report(db, user, start, end)
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Account", "Type", "Debits", "Credits", "Net debit balance"])
    for row in result["accounts"]:
        name = row["name"]
        if name.startswith(("=", "+", "-", "@", "\t", "\r", "\n")):
            name = "'" + name
        writer.writerow(
            [name, row["kind"], row["debit"], row["credit"], row["balance"]]
        )
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={
            "Content-Disposition": 'attachment; filename="audit-trial-balance.csv"'
        },
    )


@app.get("/api/dashboard")
def dashboard(user=Depends(current_user), db=Depends(get_db)):
    today = date.today()
    first = today.replace(day=1)
    current = report(db, user, first, today)
    all_accounts = balances(db, user, end=today)
    invs = invoice_list(db, user)
    receivables = sum(
        (Decimal(x["outstanding"]) for x in invs if x["kind"] == "sale"), Decimal(0)
    )
    payables = sum(
        (Decimal(x["outstanding"]) for x in invs if x["kind"] == "purchase"), Decimal(0)
    )
    cash = sum(
        (
            Decimal(x["balance"])
            for x in all_accounts
            if x["category"] in ("cash", "bank")
        ),
        Decimal(0),
    )
    trend = []
    for offset in range(5, -1, -1):
        month_index = today.year * 12 + today.month - 1 - offset
        year, month = divmod(month_index, 12)
        start = date(year, month + 1, 1)
        next_index = month_index + 1
        ny, nm = divmod(next_index, 12)
        end = min(today, date(ny, nm + 1, 1) - timedelta(days=1))
        values = report(db, user, start, end)
        trend.append(
            {
                "month": start.strftime("%b"),
                "income": values["income"],
                "expenses": values["expenses"],
            }
        )
    recent = db.scalars(
        select(Voucher)
        .where(Voucher.company_id == user.company_id)
        .order_by(Voucher.created_at.desc())
        .limit(6)
    )
    return {
        "month": today.strftime("%B %Y"),
        "income": current["income"],
        "expenses": current["expenses"],
        "profit": current["profit"],
        "cash": str(cash),
        "receivables": str(receivables),
        "payables": str(payables),
        "trend": trend,
        "recent": [serialize_voucher(db, user, x) for x in recent],
        "invoices": [x for x in invs if Decimal(x["outstanding"]) > 0][:5],
        "expenses_by_account": [
            x
            for x in current["accounts"]
            if x["kind"] == "expense" and Decimal(x["balance"]) > 0
        ],
    }


@app.get("/api/assistant/messages")
def chat_history(user=Depends(current_user), db=Depends(get_db)):
    messages = list(
        db.scalars(
            select(ChatMessage)
            .where(ChatMessage.user_id == user.id)
            .order_by(ChatMessage.created_at.desc())
            .limit(60)
        )
    )[::-1]
    return [message_view(db, user, x) for x in messages]


@app.post("/api/assistant/messages")
def chat(
    payload: ChatInput, request: Request, user=Depends(current_user), db=Depends(get_db)
):
    limited(request, f"chat-{user.id}")
    result = respond(db, user, payload.message)
    db.commit()
    return result


@app.post("/api/assistant/drafts/{draft_id}/confirm")
def approve(draft_id: str, user=Depends(current_user), db=Depends(get_db)):
    result = confirm(db, user, draft_id)
    db.commit()
    return result


@app.post("/api/assistant/drafts/{draft_id}/cancel")
def cancel(draft_id: str, user=Depends(current_user), db=Depends(get_db)):
    draft = db.scalar(
        select(Draft)
        .where(
            Draft.id == draft_id,
            Draft.company_id == user.company_id,
            Draft.user_id == user.id,
        )
        .with_for_update()
    )
    if not draft:
        fail("Draft not found.", 404)
    if draft.status != "pending":
        fail("Only pending drafts can be cancelled.", 409)
    draft.status = "cancelled"
    audit(db, user, "Assistant draft cancelled", draft.id)
    db.commit()
    return draft_view(db, user, draft)


@app.post("/api/documents/extract")
def extract(
    file: UploadFile = File(...),
    user=Depends(current_user),
    db=Depends(get_db),
):
    contents = file.file.read(5 * 1024 * 1024 + 1)
    if len(contents) > 5 * 1024 * 1024:
        fail("Choose a PDF smaller than 5 MB.")
    if not contents.startswith(b"%PDF"):
        fail("Only PDF files are supported.")
    try:
        reader = PdfReader(io.BytesIO(contents))
        if len(reader.pages) > 20:
            fail("Choose a PDF with at most 20 pages.")
        extracted_text = "\n".join(
            (page.extract_text() or "") for page in reader.pages
        )
    except HTTPException:
        raise
    except Exception:
        fail("This PDF could not be read. It may be encrypted or damaged.")
    extraction_mode = "text"
    truncated = len(extracted_text) > 4500
    if len(extracted_text.strip()) < 10:
        if provider_mode() != "cloud":
            fail("This PDF appears to be scanned. Configure a cloud model to run OCR.", 503)
        used = db.scalar(
            select(
                func.coalesce(func.sum(Usage.input_tokens + Usage.output_tokens), 0)
            ).where(Usage.company_id == user.company_id)
        )
        if used >= int(os.getenv("AI_TOKEN_LIMIT", "1000000")):
            fail("This company has reached its configured AI token allowance.", 429)
        extracted_text, input_tokens, output_tokens, stop_reason = extract_pdf_ocr(
            contents
        )
        db.add(
            Usage(
                company_id=user.company_id,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
            )
        )
        db.commit()
        if stop_reason == "max_tokens":
            fail("OCR reached its output limit. Split the PDF into smaller sections and try again.", 413)
        if len(extracted_text.strip()) < 10:
            fail("The provider could not read visible text from this scanned PDF.", 422)
        extraction_mode = "cloud_ocr"
        truncated = len(extracted_text) > 4500
    return {
        "text": extracted_text[:4500],
        "filename": file.filename,
        "extraction_mode": extraction_mode,
        "truncated": truncated,
    }


@app.get("/api/settings")
def settings(user=Depends(current_user), db=Depends(get_db)):
    users = db.scalars(
        select(User).where(User.company_id == user.company_id).order_by(User.name)
    )
    centres = db.scalars(
        select(CostCentre).where(CostCentre.company_id == user.company_id).order_by(CostCentre.name)
    )
    usage = db.execute(
        select(
            func.coalesce(func.sum(Usage.input_tokens), 0),
            func.coalesce(func.sum(Usage.output_tokens), 0),
        ).where(Usage.company_id == user.company_id)
    ).one()
    return {
        **identity(db, user),
        "members": [
            {
                "id": x.id,
                "name": x.name,
                "email": x.email,
                "role": x.role,
                "active": x.is_active,
            }
            for x in users
        ],
        "cost_centres": [{"id": x.id, "name": x.name, "active": x.active} for x in centres],
        "input_tokens": usage[0],
        "output_tokens": usage[1],
        "token_limit": int(os.getenv("AI_TOKEN_LIMIT", "1000000")),
    }


@app.post("/api/settings/members")
def member(payload: MemberInput, user=Depends(owner), db=Depends(get_db)):
    member = User(
        company_id=user.company_id,
        name=payload.name.strip(),
        email=payload.email.strip().lower(),
        password_hash=password_hash(payload.password),
        role=payload.role,
    )
    db.add(member)
    audit(db, user, "Member created", f"{member.email} · {member.role}")
    db.commit()
    return {"id": member.id}


@app.post("/api/settings/password")
def change_password(
    payload: PasswordChange,
    audit_session: str | None = Cookie(default=None),
    user=Depends(current_user),
    db=Depends(get_db),
):
    if not password_matches(user.password_hash, payload.current_password):
        fail("The current password is incorrect.", 400)
    if payload.current_password == payload.new_password:
        fail("Choose a new password different from the current password.")
    user.password_hash = password_hash(payload.new_password)
    current_hash = digest(audit_session) if audit_session else None
    sessions = db.scalars(select(LoginSession).where(LoginSession.user_id == user.id))
    for session in sessions:
        if session.token_hash != current_hash:
            db.delete(session)
    audit(db, user, "Password changed", "Other active sessions were signed out")
    db.commit()
    return {"ok": True}


@app.post("/api/settings/members/{member_id}")
def update_member(
    member_id: str,
    payload: MemberUpdate,
    user=Depends(owner),
    db=Depends(get_db),
):
    member = db.scalar(
        select(User).where(
            User.id == member_id,
            User.company_id == user.company_id,
        )
    )
    if not member:
        fail("Team member not found in this company.", 404)
    if member.role == "owner":
        fail("Owner access cannot be changed through team member settings.")
    changes = []
    if member.role != payload.role:
        changes.append(f"role: {member.role} → {payload.role}")
        member.role = payload.role
    if member.is_active != payload.active:
        member.is_active = payload.active
        changes.append("access restored" if payload.active else "access revoked")
        if not payload.active:
            sessions = db.scalars(
                select(LoginSession).where(LoginSession.user_id == member.id)
            )
            for session in sessions:
                db.delete(session)
    if changes:
        audit(db, user, "Team member updated", f"{member.email} · {' · '.join(changes)}")
    db.commit()
    return {"id": member.id, "role": member.role, "active": member.is_active}


@app.post("/api/settings/period-lock")
def period_lock(payload: LockInput, user=Depends(owner), db=Depends(get_db)):
    company = db.get(Company, user.company_id)
    company.locked_through = payload.locked_through
    audit(db, user, "Period lock changed", str(payload.locked_through or "Unlocked"))
    db.commit()
    return {"ok": True}


@app.post("/api/settings/company")
def update_company_settings(
    payload: CompanySettingsInput,
    user=Depends(owner),
    db=Depends(get_db),
):
    company = db.get(Company, user.company_id)
    name = payload.name.strip()
    if not name:
        fail("Company name is required.")
    if payload.financial_year_start > date.today():
        fail("Financial year start cannot be in the future.")
    changes = []
    if company.name != name:
        changes.append(f"name: {company.name} → {name}")
        company.name = name
    if company.financial_year_start != payload.financial_year_start:
        changes.append(
            f"financial year start: {company.financial_year_start} → {payload.financial_year_start}"
        )
        company.financial_year_start = payload.financial_year_start
    if changes:
        audit(db, user, "Company settings updated", " · ".join(changes))
    db.commit()
    return identity(db, user)


@app.get("/api/audit")
def activity(user=Depends(current_user), db=Depends(get_db)):
    rows = db.execute(
        select(Audit, User.name)
        .join(User, Audit.user_id == User.id)
        .where(Audit.company_id == user.company_id)
        .order_by(Audit.created_at.desc())
        .limit(200)
    )
    return [
        {
            "id": entry.id,
            "action": entry.action,
            "detail": entry.detail,
            "user": name,
            "created_at": entry.created_at.isoformat(),
        }
        for entry, name in rows
    ]


frontend = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if frontend.exists():
    app.mount("/", StaticFiles(directory=frontend, html=True), name="frontend")
