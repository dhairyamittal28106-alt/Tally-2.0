from datetime import date
from decimal import Decimal
from uuid import uuid4


def test_delivery_requires_approval_and_preserves_order_balance(owner_client):
    client = owner_client

    def post(path, payload):
        response = client.post("/api/" + path, json=payload)
        assert response.is_success, response.text
        return response.json()

    supplier = post("accounts", {"name": "Delivery supplier", "kind": "liability", "category": "supplier"})
    product = post("inventory/products", {"name": "Test marker", "sku": "MARKER"})
    warehouse = post("inventory/warehouses", {"name": "Receiving"})
    day = str(date.today())
    order = post("purchase-orders", {
        "supplier_id": supplier["id"], "order_date": day, "expected_date": day,
        "request_key": str(uuid4()), "items": [{"description": "Marker", "quantity": "3",
        "rate": "10", "product_id": product["id"], "warehouse_id": warehouse["id"]}],
    })
    message = {"message": f"Receive 1 on {order['number']} line 1 due {day}"}
    draft = post("assistant/messages", message)["draft"]
    stale = post("assistant/messages", message)["draft"]
    assert not client.get("/api/invoices").json()
    assert Decimal(draft["payload"]["total"]) == 10
    confirm = f"assistant/drafts/{draft['id']}/confirm"
    post(confirm, {})
    post(confirm, {})
    assert client.post(f"/api/assistant/drafts/{stale['id']}/confirm").status_code == 409
    post(f"purchase-orders/{order['id']}/bill", {
        "date": day, "due_date": day, "request_key": str(uuid4()),
        "items": [{"item_index": 0, "quantity": "2"}],
    })
    final = client.get("/api/purchase-orders").json()[0]
    assert final["status"] == "billed"
    assert Decimal(final["billed_total"]) == 30
    assert len(final["bills"]) == 2
    assert Decimal(client.get("/api/inventory").json()["products"][0]["quantity"]) == 3
    account = next(a for a in client.get("/api/accounts").json() if a["id"] == supplier["id"])
    assert Decimal(account["credit"]) == 30
