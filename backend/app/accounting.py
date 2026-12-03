from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import func, select, text

from .models import (
    Account,
    Audit,
    Company,
    CostCentre,
    Entry,
    Invoice,
    InvoiceAdjustment,
    Settlement,
    StockBalance,
    Voucher,
)
from .schemas import (
    BatchSettleInput,
    InvoiceAdjustmentInput,
    InvoiceInput,
    LineInput,
    VoucherInput,
)

ZERO = Decimal("0.00")


def money(value):
    return Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def default_cash_flow_category(kind, category="general"):
    if kind in ("income", "expense") or category in (
        "customer",
        "supplier",
        "tax",
    ):
        return "operating"
    if category == "capital" or kind == "equity":
        return "financing"
    return None


def fail(message, code=422):
    raise HTTPException(code, message)


def write_access(user):
    if user.role == "viewer":
        fail("Your role allows viewing only.", 403)


def audit(db, user, action, detail):
    db.add(
        Audit(
            company_id=user.company_id,
            user_id=user.id,
            action=action,
            detail=detail[:500],
        )
    )


def account(db, user, account_id):
    found = db.scalar(
        select(Account).where(
            Account.id == account_id, Account.company_id == user.company_id
        )
    )
    if not found:
        fail("Account not found in this company.", 404)
    return found


def named_account(db, user, name):
    found = db.scalar(
        select(Account).where(
            Account.company_id == user.company_id,
            func.lower(Account.name) == name.lower(),
        )
    )
    if not found:
        fail(f'Create or select the account "{name}" first.')
    return found


def validate_date(db, user, entry_date):
    company = db.get(Company, user.company_id)
    if entry_date < company.financial_year_start:
        fail("The date is before this company’s financial year start.")
    if company.locked_through and entry_date <= company.locked_through:
        fail("This accounting period is locked. Ask the owner to unlock it.")


def validate_lines(db, user, lines):
    debit, credit = ZERO, ZERO
    for line in lines:
        account(db, user, line.account_id)
        if line.cost_centre_id:
            centre = db.scalar(
                select(CostCentre).where(
                    CostCentre.id == line.cost_centre_id,
                    CostCentre.company_id == user.company_id,
                    CostCentre.active.is_(True),
                )
            )
            if not centre:
                fail("Cost centre not found in this company.", 404)
        if (line.debit > 0) == (line.credit > 0):
            fail(
                "Each line must have either a debit or a credit, never both or neither."
            )
        debit += line.debit
        credit += line.credit
    if debit != credit or debit <= 0:
        fail("Debits and credits must be equal and greater than zero.")
    return debit


def post_voucher(
    db,
    user,
    payload,
    source="manual",
    reverses_id=None,
    internal_kind=None,
    stock_allowed=False,
):
    write_access(user)
    if not stock_allowed and any(
        account(db, user, line.account_id).category == "inventory_control"
        for line in payload.lines
    ):
        fail(
            "Inventory Control is managed by stock movements and tracked invoices. Use Inventory to adjust stock."
        )
    db.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"),
        {"key": f"{user.company_id}:{payload.request_key}"},
    )
    existing = db.scalar(
        select(Voucher).where(
            Voucher.company_id == user.company_id,
            Voucher.request_key == payload.request_key,
        )
    )
    if existing:
        previous = sorted((x.account_id, x.cost_centre_id, x.debit, x.credit) for x in existing.lines)
        incoming = sorted((x.account_id, x.cost_centre_id, x.debit, x.credit) for x in payload.lines)
        if (
            previous != incoming
            or existing.date != payload.date
            or existing.description != payload.description
            or existing.kind != (internal_kind or payload.kind)
        ):
            fail(
                "This request key belongs to a different entry. Start a new entry.", 409
            )
        return existing
    validate_date(db, user, payload.date)
    validate_lines(db, user, payload.lines)
    voucher = Voucher(
        company_id=user.company_id,
        number=f"V-{uuid4().hex[:10].upper()}",
        kind=internal_kind or payload.kind,
        date=payload.date,
        description=payload.description,
        source=source,
        created_by=user.id,
        request_key=payload.request_key,
        reverses_id=reverses_id,
    )
    db.add(voucher)
    db.flush()
    for line in payload.lines:
        db.add(
            Entry(
                voucher_id=voucher.id,
                account_id=line.account_id,
                cost_centre_id=line.cost_centre_id,
                debit=line.debit,
                credit=line.credit,
            )
        )
    audit(
        db,
        user,
        "Voucher posted",
        f"{voucher.number} · {voucher.description} · {source}",
    )
    db.flush()
    return voucher


def invoice_values(payload):
    items, subtotal, tax = [], ZERO, ZERO
    for item in payload.items:
        base = money(item.quantity * item.rate)
        item_tax = money(base * item.tax_rate / 100)
        subtotal += base
        tax += item_tax
        items.append(
            {
                **item.model_dump(mode="json", exclude_none=True),
                "subtotal": str(base),
                "tax": str(item_tax),
                "total": str(base + item_tax),
            }
        )
    if subtotal + tax <= 0 or subtotal + tax > Decimal("99999999999999.99"):
        fail("Invoice total must be positive and within the supported amount range.")
    return items, subtotal, tax


def post_invoice(db, user, payload: InvoiceInput, source="manual"):
    write_access(user)
    db.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"),
        {"key": f"{user.company_id}:{payload.request_key}"},
    )
    prior = db.scalar(
        select(Voucher).where(
            Voucher.company_id == user.company_id,
            Voucher.request_key == payload.request_key,
        )
    )
    if prior:
        existing = db.scalar(select(Invoice).where(Invoice.voucher_id == prior.id))
        if not existing:
            fail(
                "This request key has already been used for a different operation.", 409
            )
        incoming_items, _, _ = invoice_values(payload)
        if (
            existing.party_id != payload.party_id
            or existing.kind != payload.kind
            or existing.date != payload.date
            or existing.due_date != payload.due_date
            or existing.items != incoming_items
        ):
            fail(
                "This request key belongs to a different invoice. Start a new invoice.",
                409,
            )
        return existing
    party = account(db, user, payload.party_id)
    expected = "customer" if payload.kind == "sale" else "supplier"
    if party.category != expected:
        fail(f"Select a {expected} account for this invoice.")
    if payload.due_date < payload.date:
        fail("Due date cannot be before the invoice date.")
    items, subtotal, tax = invoice_values(payload)
    total = subtotal + tax
    sales = payload.kind == "sale"
    from .inventory import control_account, invoice_movements, stock_account

    movements, inventory_value, cost_of_sales = invoice_movements(db, user, payload)
    main = named_account(db, user, "Sales" if sales else "Purchases")
    lines = [
        LineInput(
            account_id=party.id,
            debit=total if sales else ZERO,
            credit=ZERO if sales else total,
        ),
    ]
    main_amount = subtotal if sales else subtotal - inventory_value
    if main_amount:
        lines.append(
            LineInput(
                account_id=main.id,
                debit=ZERO if sales else main_amount,
                credit=main_amount if sales else ZERO,
            )
        )
    if inventory_value:
        lines.append(
            LineInput(account_id=stock_account(db, user).id, debit=inventory_value)
        )
    if cost_of_sales:
        lines.extend(
            [
                LineInput(
                    account_id=control_account(
                        db, user, "Cost of Goods Sold", "expense"
                    ).id,
                    debit=cost_of_sales,
                ),
                LineInput(account_id=stock_account(db, user).id, credit=cost_of_sales),
            ]
        )
    if tax:
        tax_account = named_account(db, user, "Output Tax" if sales else "Input Tax")
        lines.append(
            LineInput(
                account_id=tax_account.id,
                debit=ZERO if sales else tax,
                credit=tax if sales else ZERO,
            )
        )
    voucher = post_voucher(
        db,
        user,
        VoucherInput(
            kind="journal",
            date=payload.date,
            description=f"{'Sale to' if sales else 'Purchase from'} {party.name}",
            lines=lines,
            request_key=payload.request_key,
        ),
        source=source,
        internal_kind=payload.kind,
        stock_allowed=True,
    )
    for movement in movements:
        movement.voucher_id = voucher.id
    invoice = Invoice(
        company_id=user.company_id,
        voucher_id=voucher.id,
        party_id=party.id,
        number=f"{'INV' if sales else 'BILL'}-{uuid4().hex[:8].upper()}",
        kind=payload.kind,
        date=payload.date,
        due_date=payload.due_date,
        items=items,
        subtotal=subtotal,
        tax=tax,
        total=total,
        paid=ZERO,
    )
    db.add(invoice)
    db.flush()
    return invoice


def settle_invoice(db, user, invoice_id, payload):
    write_access(user)
    invoice = db.scalar(
        select(Invoice)
        .where(Invoice.id == invoice_id, Invoice.company_id == user.company_id)
        .with_for_update()
    )
    if not invoice:
        fail("Invoice not found.", 404)
    prior = db.scalar(
        select(Voucher).where(
            Voucher.company_id == user.company_id,
            Voucher.request_key == payload.request_key,
        )
    )
    if prior:
        prior_settlement = db.scalar(
            select(Settlement).where(
                Settlement.voucher_id == prior.id,
                Settlement.invoice_id == invoice.id,
                Settlement.reversed_by_id.is_(None),
            )
        )
        if not prior_settlement:
            fail("This request key has already been used.", 409)
        if (
            prior_settlement.amount != payload.amount
            or prior.date != payload.date
            or payload.account_id not in [x.account_id for x in prior.lines]
        ):
            fail("This request key belongs to a different payment.", 409)
        return prior
    bank = account(db, user, payload.account_id)
    if bank.category not in ("bank", "cash"):
        fail("Select a bank or cash account.")
    if payload.amount > invoice.total - invoice.paid - invoice.adjusted:
        fail("Payment exceeds the invoice’s outstanding amount.")
    if payload.date < invoice.date:
        fail("Payment date cannot be before the invoice date.")
    sale = invoice.kind == "sale"
    lines = [
        LineInput(
            account_id=bank.id,
            debit=payload.amount if sale else ZERO,
            credit=ZERO if sale else payload.amount,
        ),
        LineInput(
            account_id=invoice.party_id,
            debit=ZERO if sale else payload.amount,
            credit=payload.amount if sale else ZERO,
        ),
    ]
    voucher = post_voucher(
        db,
        user,
        VoucherInput(
            kind="receipt" if sale else "payment",
            date=payload.date,
            description=f"Settlement for {invoice.number}",
            lines=lines,
            request_key=payload.request_key,
        ),
    )
    invoice.paid += payload.amount
    db.add(
        Settlement(invoice_id=invoice.id, voucher_id=voucher.id, amount=payload.amount)
    )
    db.flush()
    return voucher


def validate_batch_settlement(db, user, payload):
    bank = account(db, user, payload.account_id)
    if bank.category not in ("bank", "cash"):
        fail("Select a bank or cash account.")
    party = account(db, user, payload.party_id)
    allocations = payload.allocations
    invoice_ids = [item.invoice_id for item in allocations]
    if len(invoice_ids) != len(set(invoice_ids)):
        fail("Each invoice can appear only once in a batch payment.")
    invoices = {}
    for invoice_id in sorted(invoice_ids):
        invoice = db.scalar(
            select(Invoice)
            .where(
                Invoice.id == invoice_id,
                Invoice.company_id == user.company_id,
            )
            .with_for_update()
        )
        if not invoice:
            fail("One of the selected invoices was not found in this company.", 404)
        if invoice.party_id != party.id:
            fail(
                "A batch payment can include invoices for one customer or supplier only."
            )
        invoices[invoice_id] = invoice
    kinds = {invoice.kind for invoice in invoices.values()}
    if len(kinds) != 1:
        fail("A batch payment cannot mix sales and purchase invoices.")
    kind = kinds.pop()
    expected_category = "customer" if kind == "sale" else "supplier"
    if party.category != expected_category:
        fail(f"Select a {expected_category} account for these invoices.")
    total = ZERO
    for allocation in allocations:
        invoice = invoices[allocation.invoice_id]
        outstanding = invoice.total - invoice.paid - invoice.adjusted
        if allocation.amount > outstanding:
            fail(f"Allocation for {invoice.number} exceeds its outstanding amount.")
        if payload.date < invoice.date:
            fail(f"Payment date cannot be before invoice {invoice.number}.")
        total += allocation.amount
    if total > Decimal("99999999999999.99"):
        fail("Batch payment exceeds the supported amount range.")
    validate_date(db, user, payload.date)
    return bank, party, invoices, kind, total


def settle_batch(db, user, payload: BatchSettleInput, source="manual"):
    write_access(user)
    db.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"),
        {"key": f"{user.company_id}:{payload.request_key}"},
    )
    prior = db.scalar(
        select(Voucher)
        .where(
            Voucher.company_id == user.company_id,
            Voucher.request_key == payload.request_key,
        )
        .with_for_update()
    )
    if prior:
        prior_settlements = list(
            db.scalars(select(Settlement).where(Settlement.voucher_id == prior.id))
        )
        if any(item.reversed_by_id for item in prior_settlements):
            fail("This payment has been reversed. Use a new request key.", 409)
        existing = {item.invoice_id: item.amount for item in prior_settlements}
        incoming = {item.invoice_id: item.amount for item in payload.allocations}
        if (
            existing != incoming
            or prior.date != payload.date
            or payload.account_id not in [line.account_id for line in prior.lines]
            or payload.party_id not in [line.account_id for line in prior.lines]
        ):
            fail(
                "This request key belongs to a different payment. Start a new entry.",
                409,
            )
        return prior
    bank, party, invoices, kind, total = validate_batch_settlement(db, user, payload)
    sale = kind == "sale"
    voucher = post_voucher(
        db,
        user,
        VoucherInput(
            kind="receipt" if sale else "payment",
            date=payload.date,
            description=f"Batch settlement for {party.name}",
            request_key=payload.request_key,
            lines=[
                LineInput(
                    account_id=bank.id,
                    debit=total if sale else ZERO,
                    credit=ZERO if sale else total,
                ),
                LineInput(
                    account_id=party.id,
                    debit=ZERO if sale else total,
                    credit=total if sale else ZERO,
                ),
            ],
        ),
        source=source,
    )
    for allocation in payload.allocations:
        invoice = invoices[allocation.invoice_id]
        invoice.paid += allocation.amount
        db.add(
            Settlement(
                invoice_id=invoice.id,
                voucher_id=voucher.id,
                amount=allocation.amount,
            )
        )
    audit(
        db,
        user,
        "Batch settlement posted",
        f"{party.name} · {len(payload.allocations)} invoices · {total}",
    )
    db.flush()
    return voucher


def reverse_voucher(db, user, voucher_id, reversal_date):
    write_access(user)
    original = db.scalar(
        select(Voucher)
        .where(Voucher.id == voucher_id, Voucher.company_id == user.company_id)
        .with_for_update()
    )
    if not original:
        fail("Voucher not found.", 404)
    if original.reverses_id or db.scalar(
        select(Voucher).where(Voucher.reverses_id == original.id)
    ):
        fail("This voucher is a reversal or has already been reversed.")
    if original.kind == "stock":
        fail(
            "Inventory vouchers must be corrected with a new stock movement so quantity and valuation stay aligned."
        )
    if db.scalar(
        select(InvoiceAdjustment.id).where(InvoiceAdjustment.voucher_id == original.id)
    ):
        fail("Invoice adjustment notes must be corrected with a new adjustment note.")
    if db.scalar(select(Invoice.id).where(Invoice.voucher_id == original.id)):
        fail("Invoice postings must be corrected with an invoice adjustment note.")
    settlements = list(
        db.scalars(
            select(Settlement)
            .where(
                Settlement.voucher_id == original.id,
                Settlement.reversed_by_id.is_(None),
            )
            .with_for_update()
        )
    )
    invoices = {}
    for invoice_id in sorted({item.invoice_id for item in settlements}):
        invoice = db.scalar(
            select(Invoice)
            .where(
                Invoice.id == invoice_id,
                Invoice.company_id == user.company_id,
            )
            .with_for_update()
        )
        if not invoice:
            fail("The invoice for this settlement was not found in this company.", 404)
        invoices[invoice_id] = invoice
    reversed_amounts = {}
    for settlement in settlements:
        reversed_amounts[settlement.invoice_id] = (
            reversed_amounts.get(settlement.invoice_id, ZERO) + settlement.amount
        )
    for invoice_id, amount in reversed_amounts.items():
        if invoices[invoice_id].paid < amount:
            fail("The invoice payment balance is inconsistent; reversal was stopped.", 409)
    if reversal_date < original.date:
        fail("Reversal cannot predate the original voucher.")
    reversal = post_voucher(
        db,
        user,
        VoucherInput(
            kind="journal",
            date=reversal_date,
            description=f"Reversal of {original.number}: {original.description}"[:500],
            request_key=f"reverse-{original.id}",
            lines=[
                LineInput(account_id=x.account_id, debit=x.credit, credit=x.debit)
                for x in original.lines
            ],
        ),
        reverses_id=original.id,
    )
    for settlement in settlements:
        settlement.reversed_by_id = reversal.id
    for invoice_id, amount in reversed_amounts.items():
        invoices[invoice_id].paid -= amount
    if settlements:
        audit(
            db,
            user,
            "Invoice settlement reversed",
            f"{original.number} · {len(settlements)} allocations",
        )
    return reversal


def validate_voucher_reversal(db, user, voucher_id, reversal_date):
    write_access(user)
    original = db.scalar(
        select(Voucher).where(
            Voucher.id == voucher_id,
            Voucher.company_id == user.company_id,
        )
    )
    if not original:
        fail("Voucher not found.", 404)
    if original.reverses_id or db.scalar(
        select(Voucher).where(
            Voucher.company_id == user.company_id,
            Voucher.reverses_id == original.id,
        )
    ):
        fail("This voucher is a reversal or has already been reversed.")
    if original.kind == "stock":
        fail(
            "Inventory vouchers must be corrected with a new stock movement so quantity and valuation stay aligned."
        )
    if db.scalar(
        select(InvoiceAdjustment.id).where(InvoiceAdjustment.voucher_id == original.id)
    ):
        fail("Invoice adjustment notes must be corrected with a new adjustment note.")
    if db.scalar(select(Invoice.id).where(Invoice.voucher_id == original.id)):
        fail("Invoice postings must be corrected with an invoice adjustment note.")
    validate_date(db, user, reversal_date)
    if reversal_date < original.date:
        fail("Reversal cannot predate the original voucher.")
    settlements = list(db.scalars(
        select(Settlement).where(
            Settlement.voucher_id == original.id,
            Settlement.reversed_by_id.is_(None),
        )
    ))
    totals = {}
    for settlement in settlements:
        totals[settlement.invoice_id] = (
            totals.get(settlement.invoice_id, ZERO) + settlement.amount
        )
    for invoice_id, total in totals.items():
        invoice = db.scalar(
            select(Invoice).where(
                Invoice.id == invoice_id,
                Invoice.company_id == user.company_id,
            )
        )
        if not invoice or invoice.paid < total:
            fail("The invoice payment balance is inconsistent; reversal was stopped.", 409)
    return original


def balances(db, user, start=None, end=None):
    query = (
        select(Entry.account_id, func.sum(Entry.debit), func.sum(Entry.credit))
        .join(Voucher, Voucher.id == Entry.voucher_id)
        .where(Voucher.company_id == user.company_id)
    )
    if start:
        query = query.where(Voucher.date >= start)
    if end:
        query = query.where(Voucher.date <= end)
    totals = {
        row[0]: (row[1], row[2]) for row in db.execute(query.group_by(Entry.account_id))
    }
    result = []
    for acc in db.scalars(
        select(Account)
        .where(Account.company_id == user.company_id)
        .order_by(Account.name)
    ):
        debit, credit = totals.get(acc.id, (ZERO, ZERO))
        result.append(
            {
                "id": acc.id,
                "name": acc.name,
                "kind": acc.kind,
                "category": acc.category,
                "cash_flow_category": acc.cash_flow_category,
                "email": acc.email,
                "debit": str(debit),
                "credit": str(credit),
                "balance": str(debit - credit),
            }
        )
    return result


def report(db, user, start=None, end=None):
    if start and end and start > end:
        fail("Start date must not be after end date.")
    period = balances(db, user, start, end)
    cumulative = balances(db, user, end=end)

    def total(rows, kind):
        return sum((Decimal(x["balance"]) for x in rows if x["kind"] == kind), ZERO)

    income = -total(period, "income")
    expenses = total(period, "expense")
    retained = -total(cumulative, "income") - total(cumulative, "expense")
    assets = total(cumulative, "asset")
    liabilities = -total(cumulative, "liability")
    equity = -total(cumulative, "equity")
    return {
        "accounts": period,
        "balance_sheet_accounts": cumulative,
        "income": str(income),
        "expenses": str(expenses),
        "profit": str(income - expenses),
        "assets": str(assets),
        "liabilities": str(liabilities),
        "equity": str(equity),
        "retained_earnings": str(retained),
        "difference": str(assets - liabilities - equity - retained),
        "debits": str(sum((Decimal(x["debit"]) for x in period), ZERO)),
        "credits": str(sum((Decimal(x["credit"]) for x in period), ZERO)),
    }


def compare_periods(db, user, start, end):
    if start > end:
        fail("Start date must not be after end date.")
    duration = (end - start).days + 1
    previous_end = start - timedelta(days=1)
    previous_start = previous_end - timedelta(days=duration - 1)
    current = report(db, user, start, end)
    previous = report(db, user, previous_start, previous_end)

    def amount(value):
        return Decimal(value)

    current_totals = {
        "income": current["income"],
        "expenses": current["expenses"],
        "profit": current["profit"],
    }
    previous_totals = {
        "income": previous["income"],
        "expenses": previous["expenses"],
        "profit": previous["profit"],
    }
    current_accounts = {row["id"]: row for row in current["accounts"]}
    previous_accounts = {row["id"]: row for row in previous["accounts"]}
    account_ids = current_accounts.keys() | previous_accounts.keys()
    rows = []
    for account_id in account_ids:
        current_row = current_accounts.get(account_id)
        previous_row = previous_accounts.get(account_id)
        source = current_row or previous_row
        current_value = (
            amount(current_row["balance"]) if current_row else Decimal(0)
        )
        previous_value = (
            amount(previous_row["balance"]) if previous_row else Decimal(0)
        )
        if source["kind"] == "income":
            current_value *= -1
            previous_value *= -1
        rows.append(
            {
                "account_id": account_id,
                "account": source["name"],
                "kind": source["kind"],
                "current": str(current_value),
                "previous": str(previous_value),
                "change": str(current_value - previous_value),
            }
        )
    rows.sort(key=lambda row: (row["kind"], row["account"].lower()))
    return {
        "current_period": {"start": str(start), "end": str(end)},
        "previous_period": {
            "start": str(previous_start),
            "end": str(previous_end),
        },
        "current": current_totals,
        "previous": previous_totals,
        "change": {
            key: str(amount(current_totals[key]) - amount(previous_totals[key]))
            for key in current_totals
        },
        "accounts": rows,
    }


def serialize_voucher(db, user, voucher):
    names = {
        x.id: x.name
        for x in db.scalars(
            select(Account).where(Account.company_id == user.company_id)
        )
    }
    allocations = db.execute(
        select(Settlement, Invoice)
        .join(Invoice, Invoice.id == Settlement.invoice_id)
        .where(
            Settlement.voucher_id == voucher.id,
            Invoice.company_id == user.company_id,
        )
        .order_by(Invoice.number)
    ).all()
    return {
        "id": voucher.id,
        "number": voucher.number,
        "kind": voucher.kind,
        "date": str(voucher.date),
        "description": voucher.description,
        "source": voucher.source,
        "reverses_id": voucher.reverses_id,
        "reversed": bool(
            db.scalar(select(Voucher.id).where(Voucher.reverses_id == voucher.id))
        ),
        "amount": str(sum((x.debit for x in voucher.lines), ZERO)),
        "lines": [
            {
                "account_id": x.account_id,
                "account": names.get(x.account_id),
                "cost_centre_id": x.cost_centre_id,
                "debit": str(x.debit),
                "credit": str(x.credit),
            }
            for x in voucher.lines
        ],
        "settlements": [
            {
                "invoice_number": invoice.number,
                "party": names.get(invoice.party_id, "Unknown account"),
                "kind": invoice.kind,
                "amount": str(settlement.amount),
                "reversed": settlement.reversed_by_id is not None,
            }
            for settlement, invoice in allocations
        ],
    }


def invoice_list(db, user):
    today = date.today()
    result = []
    invoices = list(
        db.scalars(
            select(Invoice)
            .where(Invoice.company_id == user.company_id)
            .order_by(Invoice.date.desc(), Invoice.number)
        )
    )
    stock_pool = {}
    stock_product_ids = {
        item["product_id"]
        for invoice in invoices
        for item in invoice.items
        if invoice.kind == "purchase" and item.get("product_id") and item.get("warehouse_id")
    }
    stock_warehouse_ids = {
        item["warehouse_id"]
        for invoice in invoices
        for item in invoice.items
        if invoice.kind == "purchase" and item.get("product_id") and item.get("warehouse_id")
    }
    if stock_product_ids and stock_warehouse_ids:
        for balance in db.scalars(
            select(StockBalance).where(
                StockBalance.product_id.in_(stock_product_ids),
                StockBalance.warehouse_id.in_(stock_warehouse_ids),
            )
        ):
            stock_pool[(balance.product_id, balance.warehouse_id)] = [
                balance.quantity,
                balance.value,
            ]
    adjustment_map = {}
    if invoices:
        for note in db.scalars(
            select(InvoiceAdjustment)
            .where(InvoiceAdjustment.invoice_id.in_([x.id for x in invoices]))
            .order_by(InvoiceAdjustment.date, InvoiceAdjustment.number)
        ):
            adjustment_map.setdefault(note.invoice_id, []).append(
                {
                    "id": note.id,
                    "number": note.number,
                    "kind": note.kind,
                    "date": str(note.date),
                    "reason": note.reason,
                    "subtotal": str(note.subtotal),
                    "tax": str(note.tax),
                    "total": str(note.total),
                    "returned_items": note.returned_items or [],
                }
            )
    for inv in invoices:
        party = account(db, user, inv.party_id)
        returned_values = {}
        for note in adjustment_map.get(inv.id, []):
            for item in note["returned_items"]:
                index = item["item_index"]
                totals = returned_values.setdefault(
                    index,
                    {"quantity": ZERO, "subtotal": ZERO, "tax": ZERO},
                )
                for key in totals:
                    totals[key] += Decimal(item[key])
        items = []
        for index, item in enumerate(inv.items):
            already_returned = returned_values.get(
                index,
                {"quantity": ZERO, "subtotal": ZERO, "tax": ZERO, "cost_value": ZERO},
            )
            remaining = max(
                Decimal(item["quantity"]) - already_returned["quantity"], ZERO
            )
            returnable = remaining if inv.kind == "sale" and item.get("product_id") else ZERO
            returnable_cost = ZERO
            if inv.kind == "purchase" and item.get("product_id") and item.get("warehouse_id"):
                key = (item["product_id"], item["warehouse_id"])
                available, value = stock_pool.get(key, [ZERO, ZERO])
                returnable = min(remaining, available)
                if available and returnable:
                    returnable_cost = (
                        value
                        if returnable == available
                        else money(value * returnable / available)
                    )
                    stock_pool[key] = [
                        available - returnable,
                        value - returnable_cost,
                    ]
            items.append(
                {
                    **item,
                    "item_index": index,
                    "returned_quantity": str(already_returned["quantity"]),
                    "returned_subtotal": str(already_returned["subtotal"]),
                    "returned_tax": str(already_returned["tax"]),
                    "returnable_quantity": str(returnable),
                    "returnable_cost_value": str(returnable_cost),
                }
            )
        outstanding = inv.total - inv.paid - inv.adjusted
        status = (
            "Paid"
            if outstanding <= 0 and inv.adjusted == 0
            else "Credited"
            if outstanding <= 0 and inv.paid == 0
            else "Settled"
            if outstanding <= 0
            else "Overdue"
            if inv.due_date < today
            else "Partial"
            if inv.paid > 0 or inv.adjusted > 0
            else "Unpaid"
        )
        result.append(
            {
                "id": inv.id,
                "number": inv.number,
                "kind": inv.kind,
                "party": party.name,
                "party_id": party.id,
                "date": str(inv.date),
                "due_date": str(inv.due_date),
                "subtotal": str(inv.subtotal),
                "tax": str(inv.tax),
                "total": str(inv.total),
                "paid": str(inv.paid),
                "adjusted": str(inv.adjusted),
                "adjustments": adjustment_map.get(inv.id, []),
                "outstanding": str(outstanding),
                "status": status,
                "items": items,
            }
        )
    return result


def validate_invoice_adjustment(db, user, payload):
    write_access(user)
    invoice = db.scalar(
        select(Invoice)
        .where(
            Invoice.id == payload.invoice_id,
            Invoice.company_id == user.company_id,
        )
        .with_for_update()
    )
    if not invoice:
        fail("Invoice not found in this company.", 404)
    validate_date(db, user, payload.date)
    if payload.date < invoice.date:
        fail("Adjustment date cannot be before the invoice date.")
    total = payload.subtotal + payload.tax
    if total <= 0:
        fail("Adjustment amount must be greater than zero.")
    if total > invoice.total - invoice.paid - invoice.adjusted:
        fail("Adjustment cannot exceed the invoice's remaining balance.")
    adjusted_subtotal, adjusted_tax = db.execute(
        select(
            func.coalesce(func.sum(InvoiceAdjustment.subtotal), ZERO),
            func.coalesce(func.sum(InvoiceAdjustment.tax), ZERO),
        ).where(InvoiceAdjustment.invoice_id == invoice.id)
    ).one()
    if payload.subtotal > invoice.subtotal - adjusted_subtotal:
        fail(
            "Adjustment subtotal cannot exceed the original invoice subtotal remaining."
        )
    if payload.tax > invoice.tax - adjusted_tax:
        fail("Adjustment tax cannot exceed the original invoice tax remaining.")
    return invoice, total


def adjustment_account(db, user, name, kind):
    record = db.scalar(
        select(Account).where(
            Account.company_id == user.company_id,
            func.lower(Account.name) == name.lower(),
        )
    )
    if record:
        if record.kind != kind:
            fail(f"The account {name} already exists with an incompatible type.")
        return record
    record = Account(
        company_id=user.company_id,
        name=name,
        kind=kind,
        cash_flow_category=default_cash_flow_category(kind),
    )
    db.add(record)
    db.flush()
    return record


def post_invoice_adjustment(db, user, payload, source="manual"):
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
        if (
            prior.invoice_id != payload.invoice_id
            or prior.date != payload.date
            or prior.reason != payload.reason
            or prior.subtotal != payload.subtotal
            or prior.tax != payload.tax
        ):
            fail("This request key belongs to a different adjustment note.", 409)
        return prior
    invoice, total = validate_invoice_adjustment(db, user, payload)
    party = account(db, user, invoice.party_id)
    sale = invoice.kind == "sale"
    lines = []
    if sale:
        if payload.subtotal:
            sales_returns = adjustment_account(db, user, "Sales Returns", "expense")
            lines.append(LineInput(account_id=sales_returns.id, debit=payload.subtotal))
        if payload.tax:
            output_tax = named_account(db, user, "Output Tax")
            lines.append(LineInput(account_id=output_tax.id, debit=payload.tax))
        lines.append(LineInput(account_id=party.id, credit=total))
        kind, number_prefix = "sales_credit_note", "CN"
    else:
        lines.append(LineInput(account_id=party.id, debit=total))
        if payload.subtotal:
            purchase_returns = adjustment_account(
                db, user, "Purchase Returns", "income"
            )
            lines.append(
                LineInput(account_id=purchase_returns.id, credit=payload.subtotal)
            )
        if payload.tax:
            input_tax = named_account(db, user, "Input Tax")
            lines.append(LineInput(account_id=input_tax.id, credit=payload.tax))
        kind, number_prefix = "purchase_debit_note", "DN"
    voucher = post_voucher(
        db,
        user,
        VoucherInput(
            kind="journal",
            date=payload.date,
            description=f"{number_prefix} for {invoice.number}: {payload.reason}"[:500],
            request_key=payload.request_key,
            lines=lines,
        ),
        source=source,
        internal_kind=kind,
    )
    adjustment = InvoiceAdjustment(
        company_id=user.company_id,
        invoice_id=invoice.id,
        voucher_id=voucher.id,
        kind=kind,
        number=f"{number_prefix}-{uuid4().hex[:8].upper()}",
        date=payload.date,
        reason=payload.reason,
        subtotal=payload.subtotal,
        tax=payload.tax,
        total=total,
        request_key=payload.request_key,
    )
    invoice.adjusted += total
    db.add(adjustment)
    audit(
        db,
        user,
        "Invoice adjustment posted",
        f"{adjustment.number} · {invoice.number} · {total}",
    )
    db.flush()
    return adjustment


def aging_report(db, user, as_of, kind):
    if kind not in ("sale", "purchase"):
        fail("Aging type must be sale or purchase.")
    buckets = {
        "not_due": ZERO,
        "1_30": ZERO,
        "31_60": ZERO,
        "61_90": ZERO,
        "over_90": ZERO,
    }
    parties = {}
    invoices = list(
        db.scalars(
            select(Invoice)
            .where(Invoice.company_id == user.company_id, Invoice.kind == kind)
            .order_by(Invoice.due_date, Invoice.number)
            .limit(5000)
        )
    )
    party_names = {
        item.id: item.name
        for item in db.scalars(
            select(Account).where(
                Account.company_id == user.company_id,
                Account.id.in_({x.party_id for x in invoices}),
            )
        )
    }
    for invoice in invoices:
        outstanding = invoice.total - invoice.paid - invoice.adjusted
        if outstanding <= 0:
            continue
        overdue_days = max(0, (as_of - invoice.due_date).days)
        if overdue_days == 0:
            bucket = "not_due"
        elif overdue_days <= 30:
            bucket = "1_30"
        elif overdue_days <= 60:
            bucket = "31_60"
        elif overdue_days <= 90:
            bucket = "61_90"
        else:
            bucket = "over_90"
        party_id = invoice.party_id
        if party_id not in parties:
            parties[party_id] = {
                "party_id": party_id,
                "party": party_names.get(party_id, "Unknown account"),
                "total": ZERO,
                "buckets": {name: ZERO for name in buckets},
                "invoices": [],
            }
        group = parties[party_id]
        buckets[bucket] += outstanding
        group["total"] += outstanding
        group["buckets"][bucket] += outstanding
        group["invoices"].append(
            {
                "id": invoice.id,
                "number": invoice.number,
                "date": str(invoice.date),
                "due_date": str(invoice.due_date),
                "overdue_days": overdue_days,
                "outstanding": str(outstanding),
                "bucket": bucket,
            }
        )
    party_rows = sorted(parties.values(), key=lambda x: x["total"], reverse=True)
    for party in party_rows:
        party["total"] = str(party["total"])
        party["buckets"] = {
            name: str(value) for name, value in party["buckets"].items()
        }
    return {
        "kind": kind,
        "as_of": str(as_of),
        "total": str(sum(buckets.values(), ZERO)),
        "buckets": {name: str(value) for name, value in buckets.items()},
        "parties": party_rows,
    }


def cash_forecast(db, user):
    as_of = date.today()
    account_rows = balances(db, user, end=as_of)
    opening_cash = sum(
        (
            Decimal(row["balance"])
            for row in account_rows
            if row["category"] in ("cash", "bank")
        ),
        ZERO,
    )
    definitions = [
        ("overdue", "Overdue"),
        ("today", "Due today"),
        ("next_7", "Next 7 days"),
        ("next_30", "8–30 days"),
        ("later", "Beyond 30 days"),
    ]
    buckets = {
        key: {
            "key": key,
            "label": label,
            "receivables": ZERO,
            "payables": ZERO,
            "net": ZERO,
            "projected_cash": ZERO,
            "invoices": [],
        }
        for key, label in definitions
    }
    receivables = ZERO
    payables = ZERO
    invoice_count = 0
    invoices = list(db.scalars(
        select(Invoice)
        .where(Invoice.company_id == user.company_id, Invoice.date <= as_of)
        .order_by(Invoice.due_date, Invoice.number)
    ))
    party_names = {
        item.id: item.name
        for item in db.scalars(
            select(Account).where(
                Account.company_id == user.company_id,
                Account.id.in_({invoice.party_id for invoice in invoices}),
            )
        )
    }
    for invoice in invoices:
        outstanding = invoice.total - invoice.paid - invoice.adjusted
        if outstanding <= 0:
            continue
        invoice_count += 1
        days = (invoice.due_date - as_of).days
        key = (
            "overdue"
            if days < 0
            else "today"
            if days == 0
            else "next_7"
            if days <= 7
            else "next_30"
            if days <= 30
            else "later"
        )
        bucket = buckets[key]
        if invoice.kind == "sale":
            bucket["receivables"] += outstanding
            receivables += outstanding
        else:
            bucket["payables"] += outstanding
            payables += outstanding
        if len(bucket["invoices"]) < 500:
            bucket["invoices"].append(
                {
                    "number": invoice.number,
                    "kind": invoice.kind,
                    "party": party_names.get(invoice.party_id, "Unknown account"),
                    "due_date": str(invoice.due_date),
                    "outstanding": str(outstanding),
                }
            )
    projected = opening_cash
    for bucket in buckets.values():
        bucket["net"] = bucket["receivables"] - bucket["payables"]
        projected += bucket["net"]
        bucket["projected_cash"] = projected
        for amount_key in ("receivables", "payables", "net", "projected_cash"):
            bucket[amount_key] = str(bucket[amount_key])
    return {
        "as_of": str(as_of),
        "opening_cash": str(opening_cash),
        "receivables": str(receivables),
        "payables": str(payables),
        "buckets": list(buckets.values()),
        "invoice_detail_limit": 500,
        "invoice_details_truncated": invoice_count
        > sum(len(bucket["invoices"]) for bucket in buckets.values()),
    }


def cash_book(db, user, start=None, end=None):
    if start and end and start > end:
        fail("Start date must not be after end date.")
    accounts = list(
        db.scalars(
            select(Account)
            .where(
                Account.company_id == user.company_id,
                Account.category.in_(("cash", "bank")),
            )
            .order_by(Account.name)
        )
    )
    account_ids = {item.id for item in accounts}
    account_names = {item.id: item.name for item in accounts}
    opening_by_account = {item.id: ZERO for item in accounts}
    if start and account_ids:
        opening_rows = db.execute(
            select(Entry.account_id, func.sum(Entry.debit - Entry.credit))
            .join(Voucher, Voucher.id == Entry.voucher_id)
            .where(
                Voucher.company_id == user.company_id,
                Voucher.date < start,
                Entry.account_id.in_(account_ids),
            )
            .group_by(Entry.account_id)
        )
        opening_by_account.update(
            {account_id: amount for account_id, amount in opening_rows}
        )
    query = (
        select(Entry, Voucher)
        .join(Voucher, Voucher.id == Entry.voucher_id)
        .where(
            Voucher.company_id == user.company_id,
            Entry.account_id.in_(account_ids) if account_ids else False,
        )
    )
    if start:
        query = query.where(Voucher.date >= start)
    if end:
        query = query.where(Voucher.date <= end)
    records = db.execute(query.order_by(Voucher.date, Voucher.created_at, Entry.id)).all()
    counterpart_names = {}
    voucher_ids = {voucher.id for _, voucher in records}
    if voucher_ids:
        counterpart_rows = db.execute(
            select(Entry.voucher_id, Entry.account_id, Account.name)
            .join(Account, Account.id == Entry.account_id)
            .where(
                Entry.voucher_id.in_(voucher_ids),
                Account.company_id == user.company_id,
            )
        )
        for voucher_id, account_id, name in counterpart_rows:
            counterpart_names.setdefault(voucher_id, {})[account_id] = name
    running = dict(opening_by_account)
    rows = []
    receipts = ZERO
    payments = ZERO
    for entry, voucher in records:
        running[entry.account_id] += entry.debit - entry.credit
        receipts += entry.debit
        payments += entry.credit
        names = counterpart_names.get(voucher.id, {})
        rows.append(
            {
                "account_id": entry.account_id,
                "account": account_names[entry.account_id],
                "date": str(voucher.date),
                "number": voucher.number,
                "description": voucher.description,
                "counterpart": ", ".join(
                    sorted(name for key, name in names.items() if key != entry.account_id)
                ),
                "received": str(entry.debit),
                "paid": str(entry.credit),
                "balance": str(running[entry.account_id]),
            }
        )
    opening = sum(opening_by_account.values(), ZERO)
    return {
        "start": str(start) if start else None,
        "end": str(end) if end else None,
        "accounts": [
            {
                "id": item.id,
                "name": item.name,
                "opening": str(opening_by_account[item.id]),
                "closing": str(running[item.id]),
            }
            for item in accounts
        ],
        "opening": str(opening),
        "receipts": str(receipts),
        "payments": str(payments),
        "closing": str(opening + receipts - payments),
        "rows": rows,
    }


def cash_flow_statement(db, user, start=None, end=None):
    if start and end and start > end:
        fail("Start date must not be after end date.")
    cash_accounts = list(
        db.scalars(
            select(Account)
            .where(
                Account.company_id == user.company_id,
                Account.category.in_(("cash", "bank")),
            )
            .order_by(Account.name)
        )
    )
    cash_ids = {item.id for item in cash_accounts}
    activity_accounts = {
        item.id: item
        for item in db.scalars(
            select(Account).where(Account.company_id == user.company_id)
        )
    }
    query = (
        select(Voucher)
        .join(Entry, Entry.voucher_id == Voucher.id)
        .where(
            Voucher.company_id == user.company_id,
            Entry.account_id.in_(cash_ids) if cash_ids else False,
        )
        .distinct()
    )
    if start:
        query = query.where(Voucher.date >= start)
    if end:
        query = query.where(Voucher.date <= end)
    vouchers = list(db.scalars(query.order_by(Voucher.date, Voucher.created_at)))
    grouped = {
        "operating": {},
        "investing": {},
        "financing": {},
    }
    unclassified = {}
    for voucher in vouchers:
        lines = list(
            db.scalars(
                select(Entry)
                .join(Account, Account.id == Entry.account_id)
                .where(
                    Entry.voucher_id == voucher.id,
                    Account.company_id == user.company_id,
                )
            )
        )
        cash_change = sum(
            (line.debit - line.credit for line in lines if line.account_id in cash_ids),
            ZERO,
        )
        if not cash_change:
            continue
        for line in lines:
            if line.account_id in cash_ids:
                continue
            amount = line.credit - line.debit
            if not amount:
                continue
            account_row = activity_accounts.get(line.account_id)
            if not account_row:
                continue
            destination = (
                grouped.get(account_row.cash_flow_category)
                if account_row.cash_flow_category
                else None
            )
            bucket = destination if destination is not None else unclassified
            item = bucket.setdefault(
                line.account_id,
                {
                    "account_id": line.account_id,
                    "account": account_row.name,
                    "receipts": ZERO,
                    "payments": ZERO,
                    "net": ZERO,
                    "category": account_row.cash_flow_category,
                },
            )
            item["net"] += amount
            if amount > 0:
                item["receipts"] += amount
            else:
                item["payments"] += -amount
    book = cash_book(db, user, start, end)

    def summary(items):
        rows = sorted(items.values(), key=lambda item: item["account"].lower())
        return {
            "receipts": str(sum((item["receipts"] for item in rows), ZERO)),
            "payments": str(sum((item["payments"] for item in rows), ZERO)),
            "net": str(sum((item["net"] for item in rows), ZERO)),
            "rows": [
                {
                    **item,
                    "receipts": str(item["receipts"]),
                    "payments": str(item["payments"]),
                    "net": str(item["net"]),
                }
                for item in rows
            ],
        }

    sections = {
        category: summary(grouped[category])
        for category in ("operating", "investing", "financing")
    }
    unclassified_result = summary(unclassified)
    classified_net = sum(
        (Decimal(section["net"]) for section in sections.values()), ZERO
    )
    unclassified_net = Decimal(unclassified_result["net"])
    net_change = Decimal(book["closing"]) - Decimal(book["opening"])
    return {
        "start": str(start) if start else None,
        "end": str(end) if end else None,
        "opening_cash": book["opening"],
        "closing_cash": book["closing"],
        "net_change": str(net_change),
        "sections": sections,
        "unclassified": unclassified_result,
        "reconciliation_difference": str(classified_net + unclassified_net - net_change),
        "mapping_required": len(unclassified_result["rows"]) > 0,
    }


def seed_accounts(db, company_id):
    entries = [
        ("Cash", "asset", "cash"),
        ("HDFC Bank", "asset", "bank"),
        ("Capital", "equity", "capital"),
        ("Sales", "income", "general"),
        ("Purchases", "expense", "general"),
        ("Rent", "expense", "general"),
        ("Salaries", "expense", "general"),
        ("Utilities", "expense", "general"),
        ("Marketing", "expense", "general"),
        ("Input Tax", "asset", "tax"),
        ("Output Tax", "liability", "tax"),
    ]
    for name, kind, category in entries:
        db.add(
            Account(
                company_id=company_id,
                name=name,
                kind=kind,
                category=category,
                cash_flow_category=default_cash_flow_category(kind, category),
            )
        )
    db.flush()


def seed_demo(db, user):
    from .schemas import SettleInput

    today = date.today()
    for name, kind, category in [
        ("Studio North", "asset", "customer"),
        ("Mehta & Co.", "asset", "customer"),
        ("Paperplane Design", "asset", "customer"),
        ("Sharma Traders", "liability", "supplier"),
        ("Pixel Supply", "liability", "supplier"),
    ]:
        db.add(
            Account(
                company_id=user.company_id,
                name=name,
                kind=kind,
                category=category,
                cash_flow_category=default_cash_flow_category(kind, category),
            )
        )
    db.flush()
    ids = {
        a.name: a.id
        for a in db.scalars(
            select(Account).where(Account.company_id == user.company_id)
        )
    }
    start = max(
        db.get(Company, user.company_id).financial_year_start,
        today - timedelta(days=120),
    )
    post_voucher(
        db,
        user,
        VoucherInput(
            kind="opening",
            date=start,
            description="Owner investment",
            request_key=str(uuid4()),
            lines=[
                LineInput(account_id=ids["HDFC Bank"], debit=500000),
                LineInput(account_id=ids["Capital"], credit=500000),
            ],
        ),
        source="demo",
    )
    for index in range(12):
        day = max(start, today - timedelta(days=90 - index * 8))
        customer = ["Studio North", "Mehta & Co.", "Paperplane Design"][index % 3]
        inv = post_invoice(
            db,
            user,
            InvoiceInput(
                kind="sale",
                party_id=ids[customer],
                date=day,
                due_date=day + timedelta(days=15),
                request_key=str(uuid4()),
                items=[
                    {
                        "description": [
                            "Brand identity package",
                            "Design retainer",
                            "Website design",
                        ][index % 3],
                        "quantity": 1,
                        "rate": str(18000 + index * 4500),
                        "tax_rate": 18,
                    }
                ],
            ),
            source="demo",
        )
        if index < 8:
            settle_invoice(
                db,
                user,
                inv.id,
                SettleInput(
                    account_id=ids["HDFC Bank"],
                    amount=inv.total,
                    date=day + timedelta(days=3),
                    request_key=str(uuid4()),
                ),
            )
    for index, expense in enumerate(["Rent", "Salaries", "Utilities", "Marketing"]):
        for month in range(3):
            amount = [12000, 32000, 2400, 7500][index]
            post_voucher(
                db,
                user,
                VoucherInput(
                    kind="payment",
                    date=max(start, today - timedelta(days=month * 30 + index)),
                    description=f"{expense} payment",
                    request_key=str(uuid4()),
                    lines=[
                        LineInput(account_id=ids[expense], debit=amount),
                        LineInput(account_id=ids["HDFC Bank"], credit=amount),
                    ],
                ),
                source="demo",
            )
    for index, supplier in enumerate(["Sharma Traders", "Pixel Supply"]):
        post_invoice(
            db,
            user,
            InvoiceInput(
                kind="purchase",
                party_id=ids[supplier],
                date=today - timedelta(days=8),
                due_date=today + timedelta(days=index * 10 + 2),
                request_key=str(uuid4()),
                items=[
                    {
                        "description": "Office materials",
                        "quantity": 10,
                        "rate": 1200 + index * 500,
                        "tax_rate": 18,
                    }
                ],
            ),
            source="demo",
        )


def account_ledger(db, user, account_id, start=None, end=None):
    if start and end and start > end:
        fail("Start date must not be after end date.")
    acc = account(db, user, account_id)
    query = (
        select(Entry, Voucher)
        .join(Voucher, Entry.voucher_id == Voucher.id)
        .where(Entry.account_id == acc.id, Voucher.company_id == user.company_id)
    )
    records = db.execute(query.order_by(Voucher.date, Voucher.created_at)).all()
    balance, opening, rows = Decimal(0), Decimal(0), []
    for entry, voucher in records:
        if end and voucher.date > end:
            continue
        balance += entry.debit - entry.credit
        if start and voucher.date < start:
            opening = balance
            continue
        rows.append(
            {
                "id": entry.id,
                "date": str(voucher.date),
                "number": voucher.number,
                "description": voucher.description,
                "debit": str(entry.debit),
                "credit": str(entry.credit),
                "balance": str(balance),
            }
        )
    return {
        "name": acc.name,
        "opening": str(opening),
        "closing": str(balance),
        "rows": rows,
    }
