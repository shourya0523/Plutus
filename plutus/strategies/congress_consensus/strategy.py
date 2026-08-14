from __future__ import annotations

from collections import defaultdict

from pydantic import BaseModel, Field

from plutus.domain.enums import TransactionType
from plutus.domain.models import Signal, TargetPortfolio, TargetPosition
from plutus.strategy_sdk.protocol import StrategyContext, StrategyResult


class CongressConsensusConfig(BaseModel):
    window_days: int = 30
    min_filers: int = 2
    max_position_weight: float = 0.10
    transaction_types: list[TransactionType] = Field(default_factory=lambda: [TransactionType.PURCHASE])


class CongressConsensusStrategy:
    strategy_id = "congress_consensus"
    version = "1"

    def __init__(self, config: CongressConsensusConfig | None = None) -> None:
        self.config = config or CongressConsensusConfig()

    def evaluate(self, ctx: StrategyContext) -> StrategyResult:
        if hasattr(ctx.knowledge, "disclosures"):
            rows = list(ctx.knowledge.disclosures())
        else:
            rows = []
        by_sec: dict[str, set[str]] = defaultdict(set)
        dollar: dict[str, float] = defaultdict(float)
        for row in rows:
            if row.transaction_type not in self.config.transaction_types:
                continue
            kt = row.timestamps.first_seen_at or row.timestamps.published_at
            if kt is None or kt > ctx.as_of:
                continue
            if (ctx.as_of - kt).days > self.config.window_days:
                continue
            sid = row.resolved_security_id or row.disclosed_ticker
            if not sid:
                continue
            filer = row.filer_id or row.filing_id
            by_sec[sid].add(filer)
            mid = row.amount_min or 0
            dollar[sid] += mid
        positions = []
        signals = []
        for sid, filers in by_sec.items():
            if len(filers) < self.config.min_filers:
                continue
            w = min(self.config.max_position_weight, 0.05 * len(filers))
            positions.append(TargetPosition(security_id=sid, weight=w))
            signals.append(Signal(name="congress_consensus", security_id=sid, confidence=min(1.0, len(filers) / 5)))
        cash = max(0.0, 1.0 - sum(p.weight for p in positions))
        return StrategyResult(
            signals=signals,
            thesis_refs=[],
            target_portfolio=TargetPortfolio(
                as_of=ctx.as_of, cash_weight=cash, positions=positions,
                strategy_id=self.strategy_id, strategy_version=self.version,
            ),
            diagnostics={"issuers": len(positions)},
        )
