from __future__ import annotations

from datetime import UTC, datetime

from plutus.domain.enums import RiskDecisionKind
from plutus.domain.models import OrderIntent, OrderSide
from plutus.services.portfolio.accounting import empty_portfolio
from plutus.services.risk.policy import RiskPolicy


def test_risk_rejects_unresolved() -> None:
    policy = RiskPolicy(allowlist={"AAPL"}, max_single_name_weight=0.1)
    as_of = datetime.now(UTC)
    port = empty_portfolio(as_of, 10_000)
    intents = [
        OrderIntent(security_id="UNK", side=OrderSide.BUY, quantity=10, notional=1000),
    ]
    approved, decisions = policy.evaluate(intents, port)
    assert approved == []
    assert decisions[0].decision == RiskDecisionKind.REJECTED
    assert "unsupported_instrument" in decisions[0].rules_triggered


def test_risk_resizes_overweight() -> None:
    policy = RiskPolicy(max_single_name_weight=0.1)
    as_of = datetime.now(UTC)
    port = empty_portfolio(as_of, 10_000)
    intents = [
        OrderIntent(security_id="TEST", side=OrderSide.BUY, quantity=100, notional=5000),
    ]
    approved, decisions = policy.evaluate(intents, port)
    assert decisions[0].decision == RiskDecisionKind.RESIZED
    assert approved[0].notional == 1000.0
