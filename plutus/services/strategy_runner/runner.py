from __future__ import annotations

from datetime import datetime
from typing import Any

from plutus.domain.models import DecisionLogEntry, PortfolioSnapshot, StrategyRun
from plutus.services.execution.gateways import SimulatedExecutionGateway
from plutus.services.portfolio.accounting import apply_fills, portfolio_diff
from plutus.services.risk.policy import RiskPolicy
from plutus.strategy_sdk.protocol import Strategy, StrategyContext, StrategyResult


class StrategyRunner:
    def __init__(
        self,
        strategy: Strategy,
        *,
        risk: RiskPolicy | None = None,
        gateway: SimulatedExecutionGateway | None = None,
        prices: dict[str, float] | None = None,
    ) -> None:
        self.strategy = strategy
        self.risk = risk or RiskPolicy(max_single_name_weight=1.0, allowlist=None)
        self.prices = prices or {}
        self.gateway = gateway or SimulatedExecutionGateway(self.prices)

    def run(
        self,
        *,
        as_of: datetime,
        knowledge: Any,
        market: Any,
        portfolio: PortfolioSnapshot,
        config: dict[str, Any] | None = None,
    ) -> tuple[StrategyRun, PortfolioSnapshot, list[DecisionLogEntry]]:
        ctx = StrategyContext(
            as_of=as_of,
            knowledge=knowledge,
            market=market,
            portfolio=portfolio,
            config=config or {},
        )
        result: StrategyResult = self.strategy.evaluate(ctx)
        intents = portfolio_diff(portfolio, result.target_portfolio)
        # fill quantity using market prices when portfolio has no position yet
        priced = []
        for intent in intents:
            px = self.prices.get(intent.security_id) or getattr(market, "last_price", lambda *_: 1.0)(
                intent.security_id, as_of
            )
            qty = intent.notional / px if px else 0.0
            priced.append(intent.model_copy(update={"quantity": qty, "last_price": px}))
        approved, decisions = self.risk.evaluate(priced, portfolio)
        orders = self.gateway.submit(approved)
        fills = getattr(self.gateway, "fills", [])
        new_portfolio = apply_fills(portfolio.model_copy(update={"as_of": as_of}), fills, self.prices)
        run = StrategyRun(
            strategy_id=self.strategy.strategy_id,
            strategy_version=self.strategy.version,
            as_of=as_of,
            target_portfolio=result.target_portfolio,
            signals=result.signals,
            thesis_refs=result.thesis_refs,
            diagnostics=result.diagnostics,
        )
        log = [
            DecisionLogEntry(
                as_of=as_of,
                strategy_id=self.strategy.strategy_id,
                strategy_version=self.strategy.version,
                what_changed="strategy_evaluate",
                knowledge_cutoff=as_of,
                thesis_ids=result.thesis_refs,
                target_portfolio_id=result.target_portfolio.target_portfolio_id,
                risk_decision_ids=[d.risk_decision_id for d in decisions],
                execution_summary={
                    "intents": len(priced),
                    "approved": len(approved),
                    "orders": len(orders),
                    "fills": len(fills),
                    "mode": type(self.gateway).__name__,
                },
            )
        ]
        return run, new_portfolio, log
