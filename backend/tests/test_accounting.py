from datetime import date, timedelta
from decimal import Decimal
from uuid import uuid4


def accounts(client):
    return {x["name"]: x for x in client.get("/api/accounts").json()}


def payment(client, amount="100.00", key=None):
    records = accounts(client)
    return {
        "kind": "payment",
        "date": str(date.today()),
        "description": "Rent payment",
        "request_key": key or str(uuid4()),
        "lines": [
            {"account_id": records["Rent"]["id"], "debit": amount},
            {"account_id": records["HDFC Bank"]["id"], "credit": amount},
        ],
    }


def customer(client):
    response = client.post(
        "/api/accounts",
        json={"name": "Example Customer", "kind": "asset", "category": "customer"},
    )
    assert response.status_code == 200
    return response.json()["id"]


def invoice_payload(party):
    return {
        "kind": "sale",
        "party_id": party,
        "date": str(date.today()),
        "due_date": str(date.today() + timedelta(days=15)),
        "request_key": str(uuid4()),
        "items": [
            {
                "description": "Consulting",
                "quantity": "3",
                "rate": "333.33",
                "tax_rate": "18",
            }
        ],
    }


def test_auth_required(client):
    assert client.get("/api/accounts").status_code == 401


def test_tax_summary_groups_posted_invoice_lines(owner_client):
    party = customer(owner_client)
    response = owner_client.post("/api/invoices", json=invoice_payload(party))
    assert response.status_code == 200, response.text
    summary = owner_client.get(
        f"/api/reports/tax-summary?start={date.today()}&end={date.today()}"
    )
    assert summary.status_code == 200, summary.text
    data = summary.json()
    assert data["invoice_count"] == 1
    assert any(
        row["direction"] == "output" and Decimal(row["rate"]) == Decimal("18")
        for row in data["rows"]
    )
    exported = owner_client.get(
        f"/api/reports/tax-summary/export?start={date.today()}&end={date.today()}"
    )
    assert exported.status_code == 200
    assert "Output tax" in exported.text


def test_cost_centre_report_includes_allocated_voucher(owner_client):
    centre = owner_client.post("/api/cost-centres", json={"name": "IIT Bombay Project"})
    assert centre.status_code == 200, centre.text
    payload = payment(owner_client, "250.00")
    payload["lines"][0]["cost_centre_id"] = centre.json()["id"]
    payload["lines"][1]["cost_centre_id"] = centre.json()["id"]
    assert owner_client.post("/api/vouchers", json=payload).status_code == 200
    report_response = owner_client.get("/api/reports/cost-centres")
    assert report_response.status_code == 200
    row = report_response.json()["rows"][0]
    assert row["name"] == "IIT Bombay Project"
    assert row["vouchers"] == 1


def test_budget_variance_tracks_expense_debits(owner_client):
    accounts_map = accounts(owner_client)
    budget = owner_client.post(
        "/api/budgets",
        json={
            "account_id": accounts_map["Rent"]["id"],
            "period_start": str(date.today()),
            "period_end": str(date.today()),
            "amount": "500.00",
        },
    )
    assert budget.status_code == 200, budget.text
    assert owner_client.post("/api/vouchers", json=payment(owner_client, "250.00")).status_code == 200
    rows = owner_client.get("/api/reports/budgets").json()
    assert rows[0]["actual"] == "250.00"
    assert rows[0]["variance"] == "250.00"


def test_balanced_posting_and_report(owner_client):
    response = owner_client.post("/api/vouchers", json=payment(owner_client))
    assert response.status_code == 200, response.text
    result = owner_client.get("/api/reports").json()
    assert Decimal(result["debits"]) == Decimal("100")
    assert Decimal(result["credits"]) == Decimal("100")
    assert Decimal(result["profit"]) == Decimal("-100")
    assert Decimal(result["difference"]) == 0


def test_unbalanced_posting_rolls_back(owner_client):
    payload = payment(owner_client)
    payload["lines"][1]["credit"] = "99.99"
    assert owner_client.post("/api/vouchers", json=payload).status_code == 422
    assert owner_client.get("/api/vouchers").json() == []


def test_both_sides_and_excess_precision_rejected(owner_client):
    payload = payment(owner_client)
    payload["lines"][0]["credit"] = "1"
    assert owner_client.post("/api/vouchers", json=payload).status_code == 422
    assert (
        owner_client.post(
            "/api/vouchers", json=payment(owner_client, "100.001")
        ).status_code
        == 422
    )


def test_duplicate_request_posts_once(owner_client):
    payload = payment(owner_client)
    first = owner_client.post("/api/vouchers", json=payload).json()
    second = owner_client.post("/api/vouchers", json=payload).json()
    assert first["id"] == second["id"]
    assert len(owner_client.get("/api/vouchers").json()) == 1


def test_request_key_cannot_hide_a_changed_entry(owner_client):
    payload = payment(owner_client)
    assert owner_client.post("/api/vouchers", json=payload).status_code == 200
    payload["lines"][0]["debit"] = "250"
    payload["lines"][1]["credit"] = "250"
    assert owner_client.post("/api/vouchers", json=payload).status_code == 409


def test_draft_rechecks_period_at_confirmation(owner_client):
    draft = owner_client.post(
        "/api/assistant/messages",
        json={"message": "Record 12000 Rent from HDFC Bank today"},
    ).json()["draft"]
    owner_client.post(
        "/api/settings/period-lock", json={"locked_through": str(date.today())}
    )
    assert (
        owner_client.post(f"/api/assistant/drafts/{draft['id']}/confirm").status_code
        == 422
    )
    assert owner_client.get("/api/vouchers").json() == []


def test_period_lock_is_enforced(owner_client):
    assert (
        owner_client.post(
            "/api/settings/period-lock", json={"locked_through": str(date.today())}
        ).status_code
        == 200
    )
    assert (
        owner_client.post("/api/vouchers", json=payment(owner_client)).status_code
        == 422
    )
    owner_client.post("/api/settings/period-lock", json={"locked_through": None})
    assert (
        owner_client.post("/api/vouchers", json=payment(owner_client)).status_code
        == 200
    )


def test_invoice_rounding_partial_payment_and_reports(owner_client):
    party = customer(owner_client)
    response = owner_client.post("/api/invoices", json=invoice_payload(party))
    assert response.status_code == 200, response.text
    invoice_id = response.json()["id"]
    invoice = owner_client.get("/api/invoices").json()[0]
    assert Decimal(invoice["subtotal"]) == Decimal("999.99")
    assert Decimal(invoice["tax"]) == Decimal("180.00")
    assert Decimal(invoice["total"]) == Decimal("1179.99")
    payload = {
        "account_id": accounts(owner_client)["HDFC Bank"]["id"],
        "amount": "500",
        "date": str(date.today()),
        "request_key": str(uuid4()),
    }
    first = owner_client.post(f"/api/invoices/{invoice_id}/settle", json=payload)
    assert first.status_code == 200, first.text
    again = owner_client.post(f"/api/invoices/{invoice_id}/settle", json=payload)
    assert again.json()["id"] == first.json()["id"]
    invoice = owner_client.get("/api/invoices").json()[0]
    assert invoice["status"] == "Partial"
    assert Decimal(invoice["outstanding"]) == Decimal("679.99")
    result = owner_client.get("/api/reports").json()
    assert Decimal(result["profit"]) == Decimal("999.99")
    assert Decimal(result["difference"]) == 0
    payload.update(amount="680", request_key=str(uuid4()))
    assert (
        owner_client.post(
            f"/api/invoices/{invoice_id}/settle", json=payload
        ).status_code
        == 422
    )


def test_invalid_invoice_does_not_post(owner_client):
    payload = invoice_payload(accounts(owner_client)["Rent"]["id"])
    assert owner_client.post("/api/invoices", json=payload).status_code == 422
    assert owner_client.get("/api/vouchers").json() == []


def test_reversal_preserves_history(owner_client):
    original = owner_client.post("/api/vouchers", json=payment(owner_client)).json()
    path = f"/api/vouchers/{original['id']}/reverse?reversal_date={date.today()}"
    assert owner_client.post(path).status_code == 200
    assert owner_client.post(path).status_code == 422
    rows = owner_client.get("/api/vouchers").json()
    assert len(rows) == 2
    assert any(x["reverses_id"] == original["id"] for x in rows)
    assert Decimal(owner_client.get("/api/reports").json()["profit"]) == 0


def test_assistant_requires_confirmation_and_is_idempotent(owner_client):
    response = owner_client.post(
        "/api/assistant/messages",
        json={"message": "Record 12000 Rent from HDFC Bank today"},
    )
    assert response.status_code == 200, response.text
    draft = response.json()["draft"]
    assert draft["status"] == "pending"
    assert owner_client.get("/api/vouchers").json() == []
    first = owner_client.post(f"/api/assistant/drafts/{draft['id']}/confirm")
    assert first.status_code == 200, first.text
    second = owner_client.post(f"/api/assistant/drafts/{draft['id']}/confirm")
    assert first.json()["result_id"] == second.json()["result_id"]
    assert len(owner_client.get("/api/vouchers").json()) == 1
    assert Decimal(owner_client.get("/api/reports").json()["expenses"]) == 12000


def test_cancelled_draft_cannot_post(owner_client):
    draft = owner_client.post(
        "/api/assistant/messages",
        json={"message": "Record 12000 Rent from HDFC Bank today"},
    ).json()["draft"]
    assert (
        owner_client.post(f"/api/assistant/drafts/{draft['id']}/cancel").status_code
        == 200
    )
    assert (
        owner_client.post(f"/api/assistant/drafts/{draft['id']}/confirm").status_code
        == 409
    )
    assert owner_client.get("/api/vouchers").json() == []


def test_viewer_cannot_write(owner_client):
    payload = payment(owner_client)
    email = f"{uuid4().hex}@example.test"
    assert (
        owner_client.post(
            "/api/settings/members",
            json={
                "name": "Viewer User",
                "email": email,
                "password": "TestPassword123!",
                "role": "viewer",
            },
        ).status_code
        == 200
    )
    owner_client.post("/api/auth/logout")
    assert (
        owner_client.post(
            "/api/auth/login", json={"email": email, "password": "TestPassword123!"}
        ).status_code
        == 200
    )
    assert owner_client.get("/api/accounts").status_code == 200
    assert owner_client.post("/api/vouchers", json=payload).status_code == 403
    assert (
        owner_client.post(
            "/api/assistant/messages",
            json={"message": "Record 12000 Rent from HDFC Bank today"},
        ).status_code
        == 403
    )
    assert (
        owner_client.post(
            "/api/settings/period-lock", json={"locked_through": None}
        ).status_code
        == 403
    )


def test_cross_company_access_is_blocked(owner_client):
    payload = payment(owner_client)
    foreign_account = payload["lines"][0]["account_id"]
    owner_client.post("/api/auth/logout")
    response = owner_client.post(
        "/api/auth/setup",
        json={
            "company": "Other Company",
            "name": "Other Owner",
            "email": f"{uuid4().hex}@example.test",
            "password": "TestPassword123!",
        },
    )
    assert response.status_code == 200
    assert (
        owner_client.get(f"/api/accounts/{foreign_account}/ledger").status_code == 404
    )
    assert owner_client.post("/api/vouchers", json=payload).status_code == 404


def test_csrf_origin_is_rejected(owner_client):
    response = owner_client.post(
        "/api/vouchers",
        json=payment(owner_client),
        headers={"Origin": "https://untrusted.example"},
    )
    assert response.status_code == 403


def test_report_date_range(owner_client):
    owner_client.post("/api/vouchers", json=payment(owner_client))
    future = str(date.today() + timedelta(days=1))
    result = owner_client.get("/api/reports", params={"start": future}).json()
    assert Decimal(result["profit"]) == 0
    assert Decimal(result["retained_earnings"]) == -100
    assert (
        owner_client.get(
            "/api/reports", params={"start": future, "end": str(date.today())}
        ).status_code
        == 422
    )


def test_demo_is_balanced(client):
    response = client.post(
        "/api/auth/setup",
        json={
            "company": "Demo Test",
            "name": "Demo Owner",
            "email": f"{uuid4().hex}@example.test",
            "password": "TestPassword123!",
            "demo": True,
        },
    )
    assert response.status_code == 200, response.text
    result = client.get("/api/reports").json()
    assert Decimal(result["difference"]) == 0
    assert Decimal(result["debits"]) == Decimal(result["credits"])
    assert len(client.get("/api/invoices").json()) == 14


def test_document_rejects_non_pdf(owner_client):
    result = owner_client.post(
        "/api/documents/extract",
        files={"file": ("bad.pdf", b"not a pdf", "application/pdf")},
    )
    assert result.status_code == 422


def test_export_contains_real_totals(owner_client):
    owner_client.post("/api/vouchers", json=payment(owner_client))
    result = owner_client.get("/api/reports/export")
    assert result.status_code == 200
    assert "Rent,expense,100.00,0.00,100.00" in result.text
