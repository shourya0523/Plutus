from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from plutus.agent_contracts.tools import TOOL_NAMES, assert_no_execute_trade
from plutus.domain.models import OrderIntent, Thesis
from plutus.services.portfolio.accounting import empty_portfolio
from plutus.services.risk.policy import RiskPolicy


class InvestmentTools:
    """Platform MCP/API tools. No execute_trade."""

    def __init__(
        self,
        *,
        theses: list[Thesis] | None = None,
        securities: dict[str, dict[str, Any]] | None = None,
        portfolio: dict[str, Any] | None = None,
        experiments: list[dict[str, Any]] | None = None,
        intents: dict[str, OrderIntent] | None = None,
        strategy_versions: list[dict[str, str]] | None = None,
        evidence: list[dict[str, Any]] | None = None,
        backtests: dict[str, dict[str, Any]] | None = None,
        risk: RiskPolicy | None = None,
    ) -> None:
        assert_no_execute_trade()
        self.theses = {t.thesis_id: t for t in (theses or [])}
        self.securities = securities or {}
        self.portfolio = portfolio or {}
        self.experiments = experiments or []
        self.intents = intents or {}
        self.strategy_versions = strategy_versions or []
        self.evidence = evidence or []
        self.backtests = backtests or {}
        self.risk = risk or RiskPolicy()

    def search_evidence(self, query: str) -> list[dict[str, Any]]:
        q = query.lower()
        return [e for e in self.evidence if q in str(e).lower()]

    def get_security(self, security_id: str) -> dict[str, Any]:
        return self.securities.get(security_id, {"security_id": security_id})

    def get_thesis(self, thesis_id: str) -> dict[str, Any]:
        t = self.theses[thesis_id]
        return t.model_dump(mode="json")

    def get_thesis_history(self, security_id: str) -> list[dict[str, Any]]:
        return [t.model_dump(mode="json") for t in self.theses.values() if t.security_id == security_id]

    def explain_position(self, security_id: str) -> dict[str, Any]:
        related = [t.model_dump(mode="json") for t in self.theses.values() if t.security_id == security_id]
        return {"security_id": security_id, "theses": related, "portfolio": self.portfolio}

    def list_strategy_versions(self) -> list[dict[str, str]]:
        return self.strategy_versions

    def run_backtest(self, experiment_id: str) -> dict[str, Any]:
        return self.backtests.get(experiment_id, {"experiment_id": experiment_id, "status": "unknown"})

    def get_backtest(self, experiment_id: str) -> dict[str, Any]:
        return self.run_backtest(experiment_id)

    def compare_experiments(self, ids: list[str]) -> dict[str, Any]:
        found = [e for e in self.experiments if e.get("experiment_id") in ids]
        return {"experiments": found}

    def get_portfolio(self) -> dict[str, Any]:
        return self.portfolio

    def get_risk(self) -> dict[str, Any]:
        return {"policy_version": self.risk.policy_version, "max_single_name_weight": self.risk.max_single_name_weight}

    def propose_trade(self, security_id: str, side: str, notional: float) -> dict[str, Any]:
        from plutus.domain.enums import OrderSide

        intent = OrderIntent(security_id=security_id, side=OrderSide(side), quantity=0, notional=notional)
        port = empty_portfolio(datetime.now(UTC), 100_000)
        approved, decisions = self.risk.evaluate([intent], port)
        self.intents[intent.intent_id] = intent
        return {
            "intent": intent.model_dump(mode="json"),
            "risk": [d.model_dump(mode="json") for d in decisions],
            "approved": [a.model_dump(mode="json") for a in approved],
            "executed": False,
        }

    def get_order_intent(self, intent_id: str) -> dict[str, Any]:
        return self.intents[intent_id].model_dump(mode="json")

    def dispatch(self, name: str, **kwargs: Any) -> Any:
        if name not in TOOL_NAMES:
            raise KeyError(name)
        method = name.split(".", 1)[1]
        return getattr(self, method)(**kwargs)
