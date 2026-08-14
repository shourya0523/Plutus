from __future__ import annotations

from fastapi.testclient import TestClient
from plutus.agent_contracts.tools import FORBIDDEN_TOOLS, TOOL_NAMES, assert_no_execute_trade
from plutus.api.app import app


def test_health_live_disabled() -> None:
    client = TestClient(app)
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["live_trading_enabled"] is False
    assert body["broker_write"] is False
    assert body["trading_mode"] == "BACKTEST"
    assert "investment.execute_trade" not in body["tools"]


def test_propose_intent_does_not_execute() -> None:
    client = TestClient(app)
    r = client.post(
        "/v1/order-intents",
        json={"security_id": "TEST", "side": "BUY", "notional": 1000, "quantity": 10},
    )
    assert r.status_code == 200
    assert r.json()["executed"] is False


def test_dummy_strategy_run() -> None:
    client = TestClient(app)
    r = client.post("/v1/strategy-runs", json={"strategy_id": "dummy", "symbol": "TEST"})
    assert r.status_code == 200
    assert r.json()["run"]["strategy_id"] == "dummy"
    assert r.json()["portfolio"]["positions"]


def test_no_execute_route() -> None:
    paths = {getattr(route, "path", "") for route in app.routes}
    for p in paths:
        assert "execute" not in p.lower()
        assert "submit-order" not in p.lower()


def test_agent_contracts_omit_execute() -> None:
    assert_no_execute_trade()
    assert "investment.execute_trade" not in TOOL_NAMES
    for f in FORBIDDEN_TOOLS:
        assert f not in TOOL_NAMES


def test_openapi_omits_execute() -> None:
    client = TestClient(app)
    spec = client.get("/openapi.json").json()
    blob = str(spec).lower()
    assert "execute_trade" not in blob
    assert "execute-trade" not in blob
