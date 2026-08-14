from __future__ import annotations

from collections import defaultdict
from datetime import datetime

from pydantic import BaseModel

from plutus.domain.enums import ThirteenFSignalKind
from plutus.domain.models import Signal, TargetPortfolio, TargetPosition
from plutus.strategy_sdk.protocol import StrategyContext, StrategyResult


class Holding(BaseModel):
    manager_id: str
    cusip: str
    security_id: str
    value: float
    shares: float
    period_of_report: datetime
    filed_at: datetime


class ThirteenFConvictionConfig(BaseModel):
    kind: ThirteenFSignalKind = ThirteenFSignalKind.TOP_N_CONVICTION
    top_n: int = 10
    max_position_weight: float = 0.10
    managers: list[str] | None = None


class ThirteenFConvictionStrategy:
    strategy_id = "thirteen_f_conviction"
    version = "1"

    def __init__(self, config: ThirteenFConvictionConfig | None = None, holdings: list[Holding] | None = None) -> None:
        self.config = config or ThirteenFConvictionConfig()
        self.holdings = holdings or []

    def evaluate(self, ctx: StrategyContext) -> StrategyResult:
        visible = [h for h in self.holdings if h.filed_at <= ctx.as_of]
        if self.config.managers:
            visible = [h for h in visible if h.manager_id in self.config.managers]
        scored = _score(visible, self.config.kind, ctx.as_of, self.config.top_n)
        positions = []
        signals = []
        n = max(len(scored), 1)
        w = min(self.config.max_position_weight, 1.0 / n)
        for sid, score in scored:
            positions.append(TargetPosition(security_id=sid, weight=w))
            signals.append(Signal(name=self.config.kind.value, security_id=sid, weight=w, metadata={"score": score}))
        cash = max(0.0, 1.0 - sum(p.weight for p in positions))
        return StrategyResult(
            signals=signals,
            thesis_refs=[],
            target_portfolio=TargetPortfolio(
                as_of=ctx.as_of, cash_weight=cash, positions=positions,
                strategy_id=self.strategy_id, strategy_version=self.version,
            ),
            diagnostics={"kind": self.config.kind.value, "visible": len(visible)},
        )


def _score(holdings: list[Holding], kind: ThirteenFSignalKind, as_of: datetime, top_n: int) -> list[tuple[str, float]]:
    by_mgr_period: dict[tuple[str, datetime], dict[str, Holding]] = defaultdict(dict)
    for h in holdings:
        by_mgr_period[(h.manager_id, h.period_of_report)][h.security_id] = h
    latest: dict[str, datetime] = {}
    prev: dict[str, datetime] = {}
    for mgr, period in by_mgr_period:
        if mgr not in latest or period > latest[mgr]:
            if mgr in latest:
                prev[mgr] = latest[mgr]
            latest[mgr] = period
    scores: dict[str, float] = defaultdict(float)
    if kind == ThirteenFSignalKind.TOP_N_CONVICTION:
        for mgr, period in latest.items():
            items = sorted(by_mgr_period[(mgr, period)].values(), key=lambda x: x.value, reverse=True)[:top_n]
            for h in items:
                scores[h.security_id] += h.value
    elif kind == ThirteenFSignalKind.NEW_POSITION:
        for mgr, period in latest.items():
            cur = set(by_mgr_period[(mgr, period)])
            old = set(by_mgr_period[(mgr, prev[mgr])]) if mgr in prev else set()
            for sid in cur - old:
                scores[sid] += 1
    elif kind == ThirteenFSignalKind.EXITED_POSITION:
        for mgr, period in latest.items():
            cur = set(by_mgr_period[(mgr, period)])
            old = set(by_mgr_period[(mgr, prev[mgr])]) if mgr in prev else set()
            for sid in old - cur:
                scores[sid] += 1
    elif kind == ThirteenFSignalKind.QOQ_INCREASE:
        for mgr, period in latest.items():
            if mgr not in prev:
                continue
            for sid, h in by_mgr_period[(mgr, period)].items():
                old_h = by_mgr_period[(mgr, prev[mgr])].get(sid)
                if old_h and h.value > old_h.value:
                    scores[sid] += h.value - old_h.value
    elif kind == ThirteenFSignalKind.QOQ_DECREASE:
        for mgr, period in latest.items():
            if mgr not in prev:
                continue
            for sid, old_h in by_mgr_period[(mgr, prev[mgr])].items():
                new_h = by_mgr_period[(mgr, period)].get(sid)
                if new_h and new_h.value < old_h.value:
                    scores[sid] += old_h.value - new_h.value
    elif kind == ThirteenFSignalKind.CONSENSUS:
        owners: dict[str, set[str]] = defaultdict(set)
        for mgr, period in latest.items():
            for sid in by_mgr_period[(mgr, period)]:
                owners[sid].add(mgr)
        for sid, mgrs in owners.items():
            if len(mgrs) >= 2:
                scores[sid] = float(len(mgrs))
    elif kind == ThirteenFSignalKind.PERSISTENCE:
        counts: dict[str, int] = defaultdict(int)
        for (_mgr, _period), book in by_mgr_period.items():
            for sid in book:
                counts[sid] += 1
        scores.update({k: float(v) for k, v in counts.items() if v >= 2})
    else:
        for mgr, period in latest.items():
            for h in by_mgr_period[(mgr, period)].values():
                scores[h.security_id] += h.value
    ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)[:top_n]
    return ranked
