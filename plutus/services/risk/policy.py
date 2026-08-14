from __future__ import annotations

from plutus.domain.enums import RiskDecisionKind
from plutus.domain.models import ApprovedOrder, OrderIntent, PortfolioSnapshot, RiskDecision


class RiskPolicy:
    def __init__(
        self,
        *,
        policy_version: str = "risk-v1",
        max_single_name_weight: float = 0.10,
        allowlist: set[str] | None = None,
        max_turnover_daily: float = 1.0,
    ) -> None:
        self.policy_version = policy_version
        self.max_single_name_weight = max_single_name_weight
        self.allowlist = allowlist
        self.max_turnover_daily = max_turnover_daily

    def evaluate(
        self,
        intents: list[OrderIntent],
        portfolio: PortfolioSnapshot,
    ) -> tuple[list[ApprovedOrder], list[RiskDecision]]:
        approved: list[ApprovedOrder] = []
        decisions: list[RiskDecision] = []
        nav = portfolio.nav or 1.0
        for intent in intents:
            rules: list[str] = []
            notional = intent.notional
            if self.allowlist is not None and intent.security_id not in self.allowlist:
                decisions.append(
                    RiskDecision(
                        intent_id=intent.intent_id,
                        policy_version=self.policy_version,
                        decision=RiskDecisionKind.REJECTED,
                        original_notional=notional,
                        approved_notional=0.0,
                        rules_triggered=["unsupported_instrument"],
                    )
                )
                continue
            max_notional = self.max_single_name_weight * nav
            decision = RiskDecisionKind.APPROVED
            if notional > max_notional:
                notional = max_notional
                decision = RiskDecisionKind.RESIZED
                rules.append("max_single_name_weight")
            qty = intent.quantity
            if intent.notional > 0:
                qty = qty * (notional / intent.notional)
            decisions.append(
                RiskDecision(
                    intent_id=intent.intent_id,
                    policy_version=self.policy_version,
                    decision=decision,
                    original_notional=intent.notional,
                    approved_notional=notional,
                    rules_triggered=rules,
                )
            )
            if notional <= 0 or qty == 0:
                continue
            approved.append(
                ApprovedOrder(
                    intent_id=intent.intent_id,
                    security_id=intent.security_id,
                    side=intent.side,
                    quantity=qty,
                    notional=notional,
                )
            )
        return approved, decisions
