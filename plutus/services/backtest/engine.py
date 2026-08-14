from __future__ import annotations

from datetime import datetime
from typing import Any

from plutus.domain.models import DecisionLogEntry, PortfolioSnapshot, StrategyRun
from plutus.services.execution.gateways import SimulatedExecutionGateway
from plutus.services.portfolio.accounting import apply_fills, empty_portfolio, portfolio_diff
from plutus.services.risk.policy import RiskPolicy
from plutus.strategy_sdk.clock import FrozenClock
from plutus.strategy_sdk.protocol import Strategy, StrategyContext


class BacktestEngine:
    def __init__(
        self,
        strategy: Strategy,
        market: Any,
        knowledge: Any,
        *,
        cash: float = 100_000.0,
        risk: RiskPolicy | None = None,
        slippage_bps: float = 0.0,
        commission: float = 0.0,
    ) -> None:
        self.strategy = strategy
        self.market = market
        self.knowledge = knowledge
        self.cash = cash
        self.risk = risk or RiskPolicy(max_single_name_weight=1.0)
        self.slippage_bps = slippage_bps
        self.commission = commission

    def run(self, dates: list[datetime]) -> dict[str, Any]:
        portfolio = empty_portfolio(dates[0], self.cash)
        snapshots: list[PortfolioSnapshot] = []
        runs: list[StrategyRun] = []
        logs: list[DecisionLogEntry] = []
        all_fills = []
        for as_of in dates:
            FrozenClock(as_of)
            kv = self.knowledge.at(as_of) if hasattr(self.knowledge, "at") else self.knowledge
            ctx = StrategyContext(
                as_of=as_of, knowledge=kv, market=self.market, portfolio=portfolio, config={}
            )
            result = self.strategy.evaluate(ctx)
            extra = {p.security_id for p in result.target_portfolio.positions}
            prices = _prices_as_of(self.market, portfolio, as_of, extra=extra)
            gw = SimulatedExecutionGateway(
                prices,
                slippage_bps=self.slippage_bps,
                commission=self.commission,
                filled_at=as_of,
            )
            intents = portfolio_diff(portfolio, result.target_portfolio)
            priced = []
            for intent in intents:
                px = prices.get(intent.security_id) or self.market.last_price(intent.security_id, as_of)
                qty = intent.notional / px if px else 0.0
                priced.append(intent.model_copy(update={"quantity": qty, "last_price": px}))
            approved, decisions = self.risk.evaluate(priced, portfolio)
            gw.submit(approved)
            portfolio = apply_fills(portfolio.model_copy(update={"as_of": as_of}), gw.fills, prices)
            all_fills.extend(gw.fills)
            run = StrategyRun(
                strategy_id=self.strategy.strategy_id,
                strategy_version=self.strategy.version,
                as_of=as_of,
                target_portfolio=result.target_portfolio,
                signals=result.signals,
                thesis_refs=result.thesis_refs,
                diagnostics=result.diagnostics,
            )
            runs.append(run)
            logs.append(
                DecisionLogEntry(
                    as_of=as_of,
                    strategy_id=self.strategy.strategy_id,
                    strategy_version=self.strategy.version,
                    what_changed="backtest_step",
                    knowledge_cutoff=as_of,
                    thesis_ids=result.thesis_refs,
                    target_portfolio_id=result.target_portfolio.target_portfolio_id,
                    risk_decision_ids=[d.risk_decision_id for d in decisions],
                    execution_summary={"fills": len(gw.fills), "nav": portfolio.nav},
                )
            )
            snapshots.append(portfolio)
        return {
            "snapshots": snapshots,
            "runs": runs,
            "logs": logs,
            "fills": all_fills,
            "final": snapshots[-1] if snapshots else portfolio,
        }


def _prices_as_of(
    market: Any,
    portfolio: PortfolioSnapshot,
    as_of: datetime,
    extra: set[str] | None = None,
) -> dict[str, float]:
    symbols = {p.security_id for p in portfolio.positions}
    if extra:
        symbols |= extra
    if hasattr(market, "prices"):
        symbols |= set(market.prices)
    out = {}
    for s in symbols:
        try:
            out[s] = market.last_price(s, as_of)
        except Exception:
            if hasattr(market, "prices") and s in market.prices:
                out[s] = market.prices[s]
    return out
