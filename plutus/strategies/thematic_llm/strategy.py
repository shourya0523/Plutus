from __future__ import annotations

from plutus.domain.models import Signal, TargetPortfolio, TargetPosition, Thesis
from plutus.services.research.nodes import construct_portfolio_from_theses
from plutus.strategy_sdk.protocol import StrategyContext, StrategyResult


class ThematicLLMStrategy:
    strategy_id = "thematic_llm"
    version = "1"

    def __init__(self, theses: list[Thesis], *, theme: str = "") -> None:
        self.theses = theses
        self.theme = theme

    def evaluate(self, ctx: StrategyContext) -> StrategyResult:
        visible = [t for t in self.theses if t.knowledge_cutoff <= ctx.as_of]
        sized = construct_portfolio_from_theses(visible)
        positions = [
            TargetPosition(security_id=p["security_id"], weight=p["weight"], thesis_ids=[p["thesis_id"]])
            for p in sized
        ]
        cash = max(0.0, 1.0 - sum(p.weight for p in positions))
        return StrategyResult(
            signals=[Signal(name="thematic", security_id=p.security_id, thesis_ids=p.thesis_ids) for p in positions],
            thesis_refs=[t.thesis_id for t in visible],
            target_portfolio=TargetPortfolio(
                as_of=ctx.as_of,
                cash_weight=cash,
                positions=positions,
                strategy_id=self.strategy_id,
                strategy_version=self.version,
            ),
            diagnostics={"theme": self.theme, "theses": len(visible)},
        )
