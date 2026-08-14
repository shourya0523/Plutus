from __future__ import annotations

from datetime import datetime

from plutus.domain.models import Signal, TargetPortfolio, TargetPosition
from plutus.strategy_sdk.protocol import StrategyContext, StrategyResult


class DummyEqualWeightStrategy:
    strategy_id = "dummy"
    version = "1"

    def __init__(self, symbol: str = "TEST") -> None:
        self.symbol = symbol

    def evaluate(self, ctx: StrategyContext) -> StrategyResult:
        target = TargetPortfolio(
            as_of=ctx.as_of,
            cash_weight=0.0,
            positions=[TargetPosition(security_id=self.symbol, weight=1.0)],
            strategy_id=self.strategy_id,
            strategy_version=self.version,
        )
        return StrategyResult(
            signals=[
                Signal(name="dummy_full_allocation", security_id=self.symbol, weight=1.0, confidence=1.0)
            ],
            thesis_refs=[],
            target_portfolio=target,
            diagnostics={"symbol": self.symbol, "as_of": ctx.as_of.isoformat()},
        )


def frozen_as_of() -> datetime:
    return datetime.fromisoformat("2024-01-02T00:00:00+00:00")
