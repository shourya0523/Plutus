from __future__ import annotations

from datetime import datetime
from typing import Any

from plutus.domain.enums import AccountType, OrderSide, RiskDecisionKind
from plutus.domain.models import ApprovedOrder, OrderIntent, PersonalInvestmentContext, PortfolioSnapshot, RiskDecision


class RiskPolicy:
    def __init__(
        self,
        *,
        policy_version: str = "risk-v1",
        max_single_name_weight: float = 0.10,
        allowlist: set[str] | None = None,
        max_turnover_daily: float = 1.0,
        require_thesis: bool = False,
        require_exit_plan: bool = False,
        reject_chase: bool = False,
        wash_sale_days: int = 30,
        sector_caps: dict[str, float] | None = None,
        recently_sold: list[dict[str, Any]] | None = None,
        personal: PersonalInvestmentContext | None = None,
    ) -> None:
        self.policy_version = policy_version
        self.max_single_name_weight = max_single_name_weight
        self.allowlist = allowlist
        self.max_turnover_daily = max_turnover_daily
        self.require_thesis = require_thesis
        self.require_exit_plan = require_exit_plan
        self.reject_chase = reject_chase
        self.wash_sale_days = wash_sale_days
        self.personal = personal
        self.sector_caps = dict(sector_caps or (personal.sector_caps if personal else {}) or {})
        self.recently_sold = list(recently_sold or (personal.recently_sold if personal else []) or [])
        self.account_type = personal.account_type if personal else AccountType.UNKNOWN

    def evaluate(
        self,
        intents: list[OrderIntent],
        portfolio: PortfolioSnapshot,
    ) -> tuple[list[ApprovedOrder], list[RiskDecision]]:
        approved: list[ApprovedOrder] = []
        decisions: list[RiskDecision] = []
        nav = portfolio.nav or 1.0
        sector_used: dict[str, float] = {}
        sold_ids = _wash_sale_ids(self.recently_sold, portfolio.as_of, self.wash_sale_days)
        for intent in intents:
            rules: list[str] = []
            notional = intent.notional
            if self.allowlist is not None and intent.security_id not in self.allowlist:
                decisions.append(_reject(intent, self.policy_version, ["unsupported_instrument"]))
                continue
            if intent.side == OrderSide.BUY and self.require_thesis and not intent.thesis_ids:
                decisions.append(_reject(intent, self.policy_version, ["missing_thesis"]))
                continue
            if intent.side == OrderSide.BUY and self.require_exit_plan:
                if not intent.event_trigger and intent.exit_limit_price is None:
                    decisions.append(_reject(intent, self.policy_version, ["missing_exit_plan"]))
                    continue
            if (
                intent.side == OrderSide.BUY
                and self.account_type == AccountType.TAXABLE
                and intent.security_id in sold_ids
            ):
                decisions.append(_reject(intent, self.policy_version, ["wash_sale_window"]))
                continue
            if (
                intent.side == OrderSide.BUY
                and self.reject_chase
                and intent.entry_limit_price is not None
                and intent.last_price is not None
                and intent.last_price > intent.entry_limit_price
            ):
                decisions.append(_reject(intent, self.policy_version, ["entry_chase"]))
                continue
            max_notional = self.max_single_name_weight * nav
            decision = RiskDecisionKind.APPROVED
            if notional > max_notional:
                notional = max_notional
                decision = RiskDecisionKind.RESIZED
                rules.append("max_single_name_weight")
            if intent.side == OrderSide.BUY and intent.sector and intent.sector in self.sector_caps:
                cap = self.sector_caps[intent.sector]
                remaining = cap - sector_used.get(intent.sector, 0.0)
                remaining_notional = remaining * nav
                if remaining_notional <= 0:
                    decisions.append(_reject(intent, self.policy_version, ["sector_cap"]))
                    continue
                if notional > remaining_notional:
                    notional = remaining_notional
                    decision = RiskDecisionKind.RESIZED
                    rules.append("sector_cap")
                sector_used[intent.sector] = sector_used.get(intent.sector, 0.0) + (notional / nav)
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


def research_risk_policy(
    personal: PersonalInvestmentContext | None = None,
    *,
    max_single_name_weight: float = 0.10,
) -> RiskPolicy:
    """Gates for LLM-proposed entries: thesis, exit, chase, wash-sale, sector caps."""
    return RiskPolicy(
        policy_version="risk-v2",
        max_single_name_weight=max_single_name_weight,
        require_thesis=True,
        require_exit_plan=True,
        reject_chase=True,
        personal=personal,
    )


def _reject(intent: OrderIntent, policy_version: str, rules: list[str]) -> RiskDecision:
    return RiskDecision(
        intent_id=intent.intent_id,
        policy_version=policy_version,
        decision=RiskDecisionKind.REJECTED,
        original_notional=intent.notional,
        approved_notional=0.0,
        rules_triggered=rules,
    )


def _wash_sale_ids(rows: list[dict[str, Any]], as_of: datetime, days: int) -> set[str]:
    out: set[str] = set()
    for row in rows:
        sid = row.get("security_id")
        sold_at = row.get("sold_at")
        if not sid or sold_at is None:
            continue
        if isinstance(sold_at, str):
            sold_at = datetime.fromisoformat(sold_at)
        if abs((as_of - sold_at).days) <= days:
            out.add(sid)
    return out
