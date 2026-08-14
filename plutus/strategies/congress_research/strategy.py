from __future__ import annotations

from pydantic import BaseModel, Field

from plutus.domain.models import PersonalInvestmentContext, TargetPortfolio
from plutus.services.research.nodes import LLMProvider
from plutus.services.research.overlay import overlay_congress_candidates, personal_context_from_config
from plutus.strategies.congress_purchase_follow.strategy import (
    CongressPurchaseFollowConfig,
    select_congress_candidates,
)
from plutus.strategy_sdk.protocol import StrategyContext, StrategyResult


class CongressResearchConfig(BaseModel):
    follow: CongressPurchaseFollowConfig = Field(default_factory=CongressPurchaseFollowConfig)
    max_position_weight: float = 0.10
    model: str = "replay-model"
    provider: str = "frozen"


class CongressResearchStrategy:
    """Congressional PIT filter, then LLM overlay for thesis / entry / exit / tax / balance."""

    strategy_id = "congress_research"
    version = "1"

    def __init__(
        self,
        config: CongressResearchConfig | None = None,
        *,
        llm: LLMProvider,
        personal: PersonalInvestmentContext | None = None,
    ) -> None:
        self.config = config or CongressResearchConfig()
        self.llm = llm
        self.personal = personal or PersonalInvestmentContext()

    def evaluate(self, ctx: StrategyContext) -> StrategyResult:
        cfg = self.config
        personal = self.personal
        if ctx.config.get("personal") or ctx.config.get("personal_context"):
            personal = personal_context_from_config(ctx.config)
        signals, scored = select_congress_candidates(ctx, cfg.follow)
        if not scored:
            return StrategyResult(
                signals=[],
                thesis_refs=[],
                target_portfolio=TargetPortfolio(
                    as_of=ctx.as_of,
                    cash_weight=1.0,
                    positions=[],
                    strategy_id=self.strategy_id,
                    strategy_version=self.version,
                ),
                diagnostics={"matched": 0, "candidates": []},
            )
        theses, positions, overlay_diag = overlay_congress_candidates(
            ctx=ctx,
            signals=signals,
            scored=scored,
            llm=self.llm,
            personal=personal,
            strategy_id=self.strategy_id,
            strategy_version=self.version,
            max_weight=cfg.max_position_weight,
            model=cfg.model,
            provider=cfg.provider,
        )
        cash = max(0.0, 1.0 - sum(p.weight for p in positions))
        return StrategyResult(
            signals=signals,
            thesis_refs=[t.thesis_id for t in theses],
            target_portfolio=TargetPortfolio(
                as_of=ctx.as_of,
                cash_weight=cash,
                positions=positions,
                strategy_id=self.strategy_id,
                strategy_version=self.version,
            ),
            diagnostics={"matched": len(signals), "names": len(positions), **overlay_diag},
        )
