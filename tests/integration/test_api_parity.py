from __future__ import annotations

from fastapi.testclient import TestClient
from plutus.agent_contracts.tools import TOOL_NAMES
from plutus.api.app import app


def test_ui_api_parity_health_and_strategies() -> None:
    client = TestClient(app)
    health = client.get("/health").json()
    strategies = client.get("/v1/strategies").json()
    risk = client.get("/v1/risk").json()
    assert health["tools"] == TOOL_NAMES
    assert any(s["strategy_id"] == "congress_purchase_follow" for s in strategies["strategies"])
    assert any(s["strategy_id"] == "congress_research" for s in strategies["strategies"])
    assert risk["broker_write"] is False
    sec = client.get("/v1/securities/VRT").json()
    assert sec["security_id"] == "VRT"
