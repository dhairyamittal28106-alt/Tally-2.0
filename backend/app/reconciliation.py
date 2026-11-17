import csv
import hashlib
import io
from datetime import UTC, datetime, timedelta
from decimal import Decimal, InvalidOperation

from sqlalchemy import select

from .accounting import account, audit, fail, post_voucher, validate_date, write_access
from .models import Entry, Invoice, Settlement, StatementBatch, StatementLine, Voucher
from .schemas import LineInput, RecordStatementInput, VoucherInput


def parse_date(value, row_number):
    value = (value or "").strip()
    for pattern in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%m/%d/%Y"):
        try:
            return datetime.strptime(value, pattern).date()
        except ValueError:
            pass
    fail(f"Row {row_number}: date must use YYYY-MM-DD or DD/MM/YYYY.")


def parse_amount(value, row_number, field):
    normalized = (value or "").strip().replace(",", "").replace("₹", "")
    if not normalized:
        return Decimal(0)
    try:
        amount = Decimal(normalized)
    except InvalidOperation:
        fail(f"Row {row_number}: {field} must be a number.")
    if amount < 0 or amount.as_tuple().exponent < -2:
        fail(
            f"Row {row_number}: {field} must be nonnegative with at most two decimals."
        )
    return amount


def import_statement(db, user, account_id, filename, content):
    write_access(user)
    bank = account(db, user, account_id)
    if bank.category not in ("bank", "cash"):
        fail("Choose a bank or cash account for this statement.")
    if len(content) > 5_000_000:
        fail("Statement files must be no larger than 5 MB.")
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        fail("Save the statement as a UTF-8 CSV file and try again.")
    reader = csv.DictReader(io.StringIO(text))
    headers = {str(x).strip().lower() for x in (reader.fieldnames or [])}
    required = {"date", "description", "debit", "credit"}
    if not required.issubset(headers):
        fail(
            "CSV needs date, description, debit, and credit columns. Use the provided template."
        )
    rows = []
    for index, row in enumerate(reader, start=2):
        normalized = {
            str(k).strip().lower(): (v or "").strip() for k, v in row.items() if k
        }
        if not any(normalized.values()):
            continue
        if len(rows) >= 5000:
            fail("A statement can contain no more than 5,000 transactions.")
        transaction_date = parse_date(normalized.get("date"), index)
        description = normalized.get("description", "")
        if not description or len(description) > 500:
            fail(
                f"Row {index}: description is required and must be 500 characters or less."
            )
        debit = parse_amount(normalized.get("debit"), index, "debit")
        credit = parse_amount(normalized.get("credit"), index, "credit")
        if (debit > 0) == (credit > 0):
            fail(f"Row {index}: enter either a debit or a credit amount, not both.")
        reference = normalized.get("reference", "")
        if len(reference) > 160:
            fail(f"Row {index}: reference must be 160 characters or less.")
        rows.append(
            {
                "date": transaction_date,
                "description": description,
                "reference": reference,
                "amount": credit - debit,
            }
        )
    if not rows:
        fail("The CSV does not contain any transactions.")
    fingerprint = hashlib.sha256(content).hexdigest()
    previous = db.scalar(
        select(StatementBatch).where(
            StatementBatch.company_id == user.company_id,
            StatementBatch.account_id == bank.id,
            StatementBatch.file_hash == fingerprint,
        )
    )
    if previous:
        return {
            "batch_id": previous.id,
            "imported": 0,
            "duplicates": len(rows),
            "already_imported": True,
        }
    batch = StatementBatch(
        company_id=user.company_id,
        account_id=bank.id,
        file_name=(filename or "statement.csv")[:255],
        file_hash=fingerprint,
        imported_by=user.id,
    )
    db.add(batch)
    db.flush()
    imported, duplicates = 0, 0
    seen_references = set()
    for row in rows:
        external_id = row["reference"] or None
        if external_id and external_id in seen_references:
            duplicates += 1
            continue
        if external_id:
            seen_references.add(external_id)
        if external_id and db.scalar(
            select(StatementLine.id).where(
                StatementLine.account_id == bank.id,
                StatementLine.external_id == external_id,
            )
        ):
            duplicates += 1
            continue
        db.add(
            StatementLine(
                batch_id=batch.id,
                company_id=user.company_id,
                account_id=bank.id,
                date=row["date"],
                description=row["description"],
                reference=row["reference"],
                external_id=external_id,
                amount=row["amount"],
            )
        )
        imported += 1
    audit(db, user, "Bank statement imported", f"{bank.name} · {imported} transactions")
    db.flush()
    return {
        "batch_id": batch.id,
        "imported": imported,
        "duplicates": duplicates,
        "already_imported": False,
    }


def candidates(db, user, line, limit=3):
    matched = select(StatementLine.matched_entry_id).where(
        StatementLine.company_id == user.company_id,
        StatementLine.matched_entry_id.is_not(None),
    )
    records = db.execute(
        select(Entry, Voucher)
        .join(Voucher, Entry.voucher_id == Voucher.id)
        .where(
            Voucher.company_id == user.company_id,
            Entry.account_id == line.account_id,
            Entry.id.not_in(matched),
            Voucher.date >= line.date - timedelta(days=5),
            Voucher.date <= line.date + timedelta(days=5),
            Entry.debit - Entry.credit == line.amount,
        )
    ).all()
    statement_words = set(line.description.lower().split())
    ranked = []
    for entry, voucher in records:
        words = set(voucher.description.lower().split())
        overlap = len(statement_words & words)
        ranked.append(
            (
                abs((voucher.date - line.date).days),
                -overlap,
                voucher.date,
                entry,
                voucher,
            )
        )
    ranked.sort(key=lambda x: (x[0], x[1], x[2]))
    return [
        {
            "entry_id": entry.id,
            "voucher_id": voucher.id,
            "voucher_number": voucher.number,
            "date": str(voucher.date),
            "description": voucher.description,
            "amount": str(entry.debit - entry.credit),
            "days_apart": distance,
        }
        for distance, _, _, entry, voucher in ranked[:limit]
    ]


def reconciliation_view(db, user, account_id):
    bank = account(db, user, account_id)
    if bank.category not in ("bank", "cash"):
        fail("Choose a bank or cash account.")
    rows = list(
        db.scalars(
            select(StatementLine)
            .where(
                StatementLine.company_id == user.company_id,
                StatementLine.account_id == bank.id,
            )
            .order_by(StatementLine.date.desc(), StatementLine.id.desc())
            .limit(1000)
        )
    )
    unmatched = [line for line in rows if line.status == "unmatched"]
    amounts = {line.amount for line in unmatched}
    matched_ids = [line.matched_entry_id for line in rows if line.matched_entry_id]
    matched_map = {}
    if matched_ids:
        matches = db.execute(
            select(Entry, Voucher)
            .join(Voucher, Voucher.id == Entry.voucher_id)
            .where(Entry.id.in_(matched_ids), Voucher.company_id == user.company_id)
        ).all()
        matched_map = {entry.id: (entry, voucher) for entry, voucher in matches}
    candidate_map = {}
    if unmatched and amounts:
        earliest = min(line.date for line in unmatched) - timedelta(days=5)
        latest = max(line.date for line in unmatched) + timedelta(days=5)
        matched_entries = select(StatementLine.matched_entry_id).where(
            StatementLine.company_id == user.company_id,
            StatementLine.matched_entry_id.is_not(None),
        )
        options = db.execute(
            select(Entry, Voucher)
            .join(Voucher, Voucher.id == Entry.voucher_id)
            .where(
                Voucher.company_id == user.company_id,
                Entry.account_id == bank.id,
                Entry.id.not_in(matched_entries),
                Voucher.date >= earliest,
                Voucher.date <= latest,
                (Entry.debit - Entry.credit).in_(amounts),
            )
        ).all()
        for entry, voucher in options:
            candidate_map.setdefault(entry.debit - entry.credit, []).append(
                (entry, voucher)
            )
    result = []
    totals = {"matched": 0, "unmatched": 0, "excluded": 0}
    for line in rows:
        totals[line.status] = totals.get(line.status, 0) + 1
        pair = matched_map.get(line.matched_entry_id)
        matched = None
        if pair:
            entry, voucher = pair
            matched = {
                "entry_id": entry.id,
                "voucher_id": voucher.id,
                "voucher_number": voucher.number,
                "date": str(voucher.date),
                "description": voucher.description,
                "amount": str(entry.debit - entry.credit),
            }
        suggestions = []
        if line.status == "unmatched":
            statement_words = set(line.description.lower().split())
            ranked = []
            for entry, voucher in candidate_map.get(line.amount, []):
                distance = abs((voucher.date - line.date).days)
                if distance > 5:
                    continue
                overlap = len(
                    statement_words & set(voucher.description.lower().split())
                )
                ranked.append((distance, -overlap, voucher.date, entry, voucher))
            ranked.sort(key=lambda x: (x[0], x[1], x[2]))
            suggestions = [
                {
                    "entry_id": entry.id,
                    "voucher_id": voucher.id,
                    "voucher_number": voucher.number,
                    "date": str(voucher.date),
                    "description": voucher.description,
                    "amount": str(entry.debit - entry.credit),
                    "days_apart": distance,
                }
                for distance, _, _, entry, voucher in ranked[:3]
            ]
        result.append(
            {
                "id": line.id,
                "date": str(line.date),
                "description": line.description,
                "reference": line.reference,
                "amount": str(line.amount),
                "status": line.status,
                "matched": matched,
                "suggestions": suggestions,
            }
        )
    return {
        "account": {"id": bank.id, "name": bank.name},
        "totals": totals,
        "transactions": result,
    }


def match_transaction(db, user, line_id, entry_id):
    write_access(user)
    line = db.scalar(
        select(StatementLine)
        .where(
            StatementLine.id == line_id,
            StatementLine.company_id == user.company_id,
        )
        .with_for_update()
    )
    if not line:
        fail("Statement transaction not found.", 404)
    if line.status != "unmatched":
        fail("This statement transaction has already been reviewed.", 409)
    entry = db.scalar(
        select(Entry)
        .join(Voucher, Voucher.id == Entry.voucher_id)
        .where(
            Entry.id == entry_id,
            Entry.account_id == line.account_id,
            Voucher.company_id == user.company_id,
        )
        .with_for_update(of=Entry)
    )
    if not entry:
        fail("Choose a ledger entry for this bank account.", 404)
    if entry.debit - entry.credit != line.amount:
        fail("Statement and ledger amounts must match exactly.")
    prior = db.scalar(
        select(StatementLine.id).where(StatementLine.matched_entry_id == entry.id)
    )
    if prior:
        fail(
            "This ledger entry is already matched to another statement transaction.",
            409,
        )
    line.status = "matched"
    line.matched_entry_id = entry.id
    line.reviewed_by = user.id
    line.reviewed_at = datetime.now(UTC)
    audit(
        db, user, "Bank transaction matched", f"Statement {line.id} · entry {entry.id}"
    )
    db.flush()
    return line


def validate_statement_entry(db, user, line_id, payload, lock=False):
    query = select(StatementLine).where(
        StatementLine.id == line_id,
        StatementLine.company_id == user.company_id,
    )
    if lock:
        query = query.with_for_update()
    line = db.scalar(query)
    if not line:
        fail("Statement transaction not found.", 404)
    if line.status != "unmatched":
        fail("This statement transaction has already been reviewed.", 409)
    bank = account(db, user, line.account_id)
    counterpart = account(db, user, payload.counterpart_account_id)
    if counterpart.id == bank.id:
        fail("Choose a different account to balance this bank transaction.")
    amount = abs(line.amount)
    if amount <= 0:
        fail("A zero-value statement transaction cannot be posted.")
    validate_date(db, user, line.date)
    if len(payload.description.strip()) < 3:
        fail("Voucher description must contain at least three characters.")
    invoice = None
    if counterpart.category in ("customer", "supplier"):
        expected_category = "customer" if line.amount > 0 else "supplier"
        expected_kind = "sale" if line.amount > 0 else "purchase"
        if counterpart.category != expected_category:
            fail(
                f"A {counterpart.category} account does not match this transaction direction."
            )
        if not payload.invoice_id:
            fail("Choose the invoice this customer receipt or supplier payment settles.")
        invoice_query = select(Invoice).where(
            Invoice.id == payload.invoice_id,
            Invoice.company_id == user.company_id,
        )
        if lock:
            invoice_query = invoice_query.with_for_update()
        invoice = db.scalar(invoice_query)
        if not invoice or invoice.party_id != counterpart.id:
            fail("Choose an invoice belonging to the selected party.", 404)
        if invoice.kind != expected_kind:
            fail("The selected invoice does not match this transaction direction.")
        if line.date < invoice.date:
            fail("The statement date cannot be before the selected invoice date.")
        if amount > invoice.total - invoice.paid - invoice.adjusted:
            fail("The statement amount exceeds the selected invoice balance.")
    elif payload.invoice_id:
        fail("Only customer or supplier entries can be allocated to an invoice.")
    return line, bank, counterpart, amount, invoice


def record_statement_transaction(
    db, user, line_id, payload: RecordStatementInput, source="manual"
):
    write_access(user)
    line, bank, counterpart, amount, invoice = validate_statement_entry(
        db, user, line_id, payload, lock=True
    )
    received = line.amount > 0
    voucher = post_voucher(
        db,
        user,
        VoucherInput(
            kind="receipt" if received else "payment",
            date=line.date,
            description=payload.description.strip(),
            request_key=f"statement-{line.id}",
            lines=[
                LineInput(
                    account_id=bank.id,
                    debit=amount if received else Decimal(0),
                    credit=Decimal(0) if received else amount,
                ),
                LineInput(
                    account_id=counterpart.id,
                    debit=Decimal(0) if received else amount,
                    credit=amount if received else Decimal(0),
                ),
            ],
        ),
        source=source,
    )
    bank_entry = db.scalar(
        select(Entry).where(
            Entry.voucher_id == voucher.id,
            Entry.account_id == bank.id,
        )
    )
    if not bank_entry:
        fail("The bank entry could not be created for this transaction.", 409)
    if invoice:
        invoice.paid += amount
        db.add(
            Settlement(invoice_id=invoice.id, voucher_id=voucher.id, amount=amount)
        )
    match_transaction(db, user, line.id, bank_entry.id)
    audit(
        db,
        user,
        "Bank statement entry recorded",
        f"{line.reference or line.id} · {voucher.number}",
    )
    db.flush()
    return voucher


def unmatch_transaction(db, user, line_id):
    write_access(user)
    line = db.scalar(
        select(StatementLine)
        .where(
            StatementLine.id == line_id,
            StatementLine.company_id == user.company_id,
        )
        .with_for_update()
    )
    if not line:
        fail("Statement transaction not found.", 404)
    if line.status != "matched":
        fail("This statement transaction is not matched.", 409)
    line.status = "unmatched"
    line.matched_entry_id = None
    line.reviewed_by = user.id
    line.reviewed_at = datetime.now(UTC)
    audit(db, user, "Bank transaction unmatched", f"Statement {line.id}")
    db.flush()
    return line
