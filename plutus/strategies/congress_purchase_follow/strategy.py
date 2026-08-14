from __future__ import annotations

from pydantic import BaseModel, Field

from plutus.domain.enums import OwnerType, TransactionType
from plutus.domain.models import DisclosureTransaction, Signal, TargetPortfolio, TargetPosition
from plutus.strategy_sdk.protocol import StrategyContext, StrategyResult


class CongressPurchaseFollowConfig(BaseModel):
    transaction_types: list[TransactionType] = Field(default_factory=lambda: [TransactionType.PURCHASE])
    owners: list[OwnerType] | None = None
    min_reported_amount: float = 15001
    max_disclosure_age_days: int = 14
    entry_delay_days: int = 0
    max_position_weight: float = 0.10
    equal_weight: bool = True
    universe: list[str] | None = None


class CongressPurchaseFollowStrategy:
    strategy_id = "congress_purchase_follow"
    version = "3"

    def __init__(self, config: CongressPurchaseFollowConfig | None = None) -> None:
        self.config = config or CongressPurchaseFollowConfig()

    def evaluate(self, ctx: StrategyContext) -> StrategyResult:
        cfg = self.config
        signals, scored = select_congress_candidates(ctx, cfg)
        if not scored:
            return StrategyResult(
                signals=[],
                thesis_refs=[],
                target_portfolio=TargetPortfolio(
                    as_of=ctx.as_of, cash_weight=1.0, positions=[],
                    strategy_id=self.strategy_id, strategy_version=self.version,
                ),
                diagnostics={"matched": 0},
            )
        n = len(scored)
        weight = min(cfg.max_position_weight, 1.0 / n) if cfg.equal_weight else None
        total = sum(scored.values()) or 1.0
        positions = []
        for sid, score in scored.items():
            w = weight if weight is not None else min(cfg.max_position_weight, score / total)
            positions.append(TargetPosition(security_id=sid, weight=w))
        cash = max(0.0, 1.0 - sum(p.weight for p in positions))
        return StrategyResult(
            signals=signals,
            thesis_refs=[],
            target_portfolio=TargetPortfolio(
                as_of=ctx.as_of,
                cash_weight=cash,
                positions=positions,
                strategy_id=self.strategy_id,
                strategy_version=self.version,
            ),
            diagnostics={"matched": len(signals), "names": len(positions)},
        )


def mid_amount(row: DisclosureTransaction) -> float | None:
    if row.amount_min is None and row.amount_max is None:
        return None
    if row.amount_min is None:
        return row.amount_max
    if row.amount_max is None:
        return row.amount_min
    return (row.amount_min + row.amount_max) / 2


def select_congress_candidates(
    ctx: StrategyContext,
    cfg: CongressPurchaseFollowConfig,
) -> tuple[list[Signal], dict[str, float]]:
    """Deterministic PIT filter. LLM must not invent names absent from this set."""
    rows: list[DisclosureTransaction] = []
    if hasattr(ctx.knowledge, "disclosures"):
        rows = ctx.knowledge.disclosures()
    scored: dict[str, float] = {}
    signals: list[Signal] = []
    for row in rows:
        if row.transaction_type not in cfg.transaction_types:
            continue
        if cfg.owners and row.owner not in cfg.owners:
            continue
        mid = mid_amount(row)
        if mid is not None and mid < cfg.min_reported_amount:
            continue
        kt = row.timestamps.first_seen_at or row.timestamps.published_at
        if kt is None:
            continue
        age = (ctx.as_of - kt).days
        if age > cfg.max_disclosure_age_days:
            continue
        if age < cfg.entry_delay_days:
            continue
        sid = row.resolved_security_id or row.disclosed_ticker
        if not sid:
            continue
        if cfg.universe and sid not in cfg.universe:
            continue
        scored[sid] = scored.get(sid, 0.0) + (mid or 1.0)
        signals.append(
            Signal(
                name="congress_purchase",
                security_id=sid,
                confidence=min(1.0, (mid or 0) / 50_000),
                metadata={"filer": row.filer_id, "filing_id": row.filing_id, "asset_raw": row.asset_raw},
            )
        )
    return signals, scored
