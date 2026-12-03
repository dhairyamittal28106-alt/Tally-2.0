from datetime import date
from types import SimpleNamespace

import httpx
from anthropic import APIConnectionError

from app import assistant


class Block:
    def __init__(self, kind, **values):
        self.type = kind
        self.__dict__.update(values)

    def model_dump(self):
        return dict(self.__dict__)


def test_cloud_tool_round_trip_requires_ui_approval(owner_client, monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-only-placeholder")
    monkeypatch.setenv("AI_MODEL", "test-model")
    accounts = {x["name"]: x["id"] for x in owner_client.get("/api/accounts").json()}
    calls = []

    def create(**kwargs):
        calls.append(kwargs)
        if len(calls) == 1:
            content = [
                Block(
                    "tool_use",
                    id="tool-one",
                    name="prepare_voucher",
                    input={
                        "kind": "payment",
                        "date": str(date.today()),
                        "description": "Cloud test rent",
                        "lines": [
                            {"account_id": accounts["Rent"], "debit": "25"},
                            {"account_id": accounts["HDFC Bank"], "credit": "25"},
                        ],
                    },
                )
            ]
        else:
            assert kwargs["messages"][-1]["content"][0]["type"] == "tool_result"
            content = [
                Block("text", text="A payment draft is ready for your approval.")
            ]
        return SimpleNamespace(
            content=content, usage=SimpleNamespace(input_tokens=100, output_tokens=30)
        )

    monkeypatch.setattr(
        assistant,
        "Anthropic",
        lambda **kwargs: SimpleNamespace(messages=SimpleNamespace(create=create)),
    )
    response = owner_client.post(
        "/api/assistant/messages", json={"message": "Prepare a rent payment of 25."}
    )
    assert response.status_code == 200, response.text
    assert len(calls) == 2
    assert response.json()["draft"]["status"] == "pending"
    assert owner_client.get("/api/vouchers").json() == []
    usage = owner_client.get("/api/settings").json()
    assert usage["input_tokens"] == 200
    assert usage["output_tokens"] == 60
    draft_id = response.json()["draft"]["id"]
    assert (
        owner_client.post(f"/api/assistant/drafts/{draft_id}/confirm").status_code
        == 200
    )
    assert len(owner_client.get("/api/vouchers").json()) == 1


def test_provider_failure_does_not_post(owner_client, monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-only-placeholder")
    monkeypatch.setenv("AI_MODEL", "test-model")

    def create(**kwargs):
        raise APIConnectionError(
            request=httpx.Request("POST", "https://example.test/messages")
        )

    monkeypatch.setattr(
        assistant,
        "Anthropic",
        lambda **kwargs: SimpleNamespace(messages=SimpleNamespace(create=create)),
    )
    response = owner_client.post(
        "/api/assistant/messages", json={"message": "Prepare a payment."}
    )
    assert response.status_code == 502
    assert owner_client.get("/api/vouchers").json() == []
    assert owner_client.get("/api/assistant/messages").json() == []


def test_company_token_limit_blocks_provider_call(owner_client, monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-only-placeholder")
    monkeypatch.setenv("AI_MODEL", "test-model")
    monkeypatch.setenv("AI_TOKEN_LIMIT", "0")
    assert (
        owner_client.post(
            "/api/assistant/messages", json={"message": "Show my accounts"}
        ).status_code
        == 429
    )
