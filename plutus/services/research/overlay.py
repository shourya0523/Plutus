from __future__ import annotations

from datetime import datetime
from typing import Any

from plutus.domain.enums import ExitKind
from plutus.domain.models import (
    ExitPlan,
    PersonalInvestmentContext,
    PortfolioSnapshot,
    Signal,
    TargetPosition,
    Thesis,
)
from plutus.services.research.nodes import (
    LLMProvider,
    LLMRequest,
    build_thesis,
    collect_evidence,
    parse_exit_plan,
    quant_verify,
    skeptical_review,
)
from plutus.strategy_sdk.protocol import StrategyContext

PROMPT_EVIDENCE = "congress-evidence-v1"
PROMPT_THESIS = "congress-thesis-v1"
PROMPT_SKEPTIC = "congress-skeptic-v1"
PROMPT_QUANT = "congress-quant-v1"
PROMPT_TAX_BALANCE = "congress-tax-balance-v1"


def personal_context_from_config(config: dict[str, Any] | None) -> PersonalInvestmentContext:
    raw = (config or {}).get("personal") or (config or {}).get("personal_context") or {}
    if isinstance(raw, PersonalInvestmentContext):
        return raw
    if not raw:
        return PersonalInvestmentContext()
    return PersonalInvestmentContext(**raw)


def last_price(market: Any, security_id: str, as_of: datetime) -> float | None:
    if market is None:
        return None
    try:
        return float(market.last_price(security_id, as_of))
    except Exception:
        prices = getattr(market, "prices", None)
        if isinstance(prices, dict) and security_id in prices:
            return float(prices[security_id])
        return None


def _book_row(portfolio: PortfolioSnapshot, security_id: str) -> dict[str, Any]:
    for pos in portfolio.positions:
        if pos.security_id == security_id:
            return {
                "security_id": security_id,
                "weight": pos.weight,
                "quantity": pos.quantity,
                "market_value": pos.market_value,
                "cost_basis": pos.cost_basis,
            }
    return {"security_id": security_id, "weight": 0.0, "quantity": 0.0, "market_value": 0.0, "cost_basis": 0.0}


def _candidate_payload(
    *,
    security_id: str,
    congress_score: float,
    signals: list[Signal],
    ctx: StrategyContext,
    personal: PersonalInvestmentContext,
    px: float | None,
) -> dict[str, Any]:
    related = [s for s in signals if s.security_id == security_id]
    return {
        "security_id": security_id,
        "as_of": ctx.as_of.isoformat(),
        "knowledge_cutoff": ctx.as_of.isoformat(),
        "last_price": px,
        "congress_score": congress_score,
        "filers": [s.metadata for s in related],
        "personal": personal.model_dump(mode="json"),
        "current": _book_row(ctx.portfolio, security_id),
    }


def research_one_candidate(
    *,
    security_id: str,
    congress_score: float,
    signals: list[Signal],
    ctx: StrategyContext,
    llm: LLMProvider,
    personal: PersonalInvestmentContext,
    strategy_id: str,
    strategy_version: str,
    model: str,
    provider: str,
) -> Thesis:
    """News + fundamentals + price overlay. Does not expand the candidate set."""
    px = last_price(ctx.market, security_id, ctx.as_of)
    payload = _candidate_payload(
        security_id=security_id,
        congress_score=congress_score,
        signals=signals,
        ctx=ctx,
        personal=personal,
        px=px,
    )
    source_ids: list[str] = []
    for signal in signals:
        if signal.security_id != security_id:
            continue
        filing_id = (signal.metadata or {}).get("filing_id")
        source_ids.append(filing_id or "src_congress")
    base = LLMRequest(
        prompt_version=PROMPT_EVIDENCE,
        model=model,
        provider=provider,
        knowledge_cutoff=ctx.as_of,
        payload=payload,
        input_source_ids=source_ids,
    )
    facts = collect_evidence(base, llm)
    thesis = build_thesis(base.model_copy(update={"prompt_version": PROMPT_THESIS}), llm, facts)
    skeptic = skeptical_review(base.model_copy(update={"prompt_version": PROMPT_SKEPTIC}), llm, thesis)
    merged = list(thesis.counterarguments)
    for point in skeptic:
        if point not in merged:
            merged.append(point)
    quant = quant_verify(base.model_copy(update={"prompt_version": PROMPT_QUANT}), llm)
    entry_reasonable = thesis.entry_reasonable
    if quant.get("skip") is True or quant.get("entry_reasonable") is False:
        entry_reasonable = False
    exit_plan = thesis.exit_plan or parse_exit_plan(quant.get("exit_plan"))
    entry_limit = thesis.entry_limit_price
    if entry_limit is None:
        entry_limit = quant.get("entry_limit_price")
    return thesis.model_copy(
        update={
            "security_id": security_id,
            "strategy_id": strategy_id,
            "strategy_version": strategy_version,
            "created_at": ctx.as_of,
            "knowledge_cutoff": ctx.as_of,
            "counterarguments": merged,
            "entry_reasonable": entry_reasonable,
            "entry_limit_price": entry_limit,
            "exit_plan": exit_plan,
            "source_ids": list(dict.fromkeys([*(thesis.source_ids or []), *[f.source_id for f in facts]])),
        }
    )


def request_tax_balance(
    *,
    theses: list[Thesis],
    ctx: StrategyContext,
    llm: LLMProvider,
    personal: PersonalInvestmentContext,
    model: str,
    provider: str,
) -> dict[str, Any]:
    req = LLMRequest(
        prompt_version=PROMPT_TAX_BALANCE,
        model=model,
        provider=provider,
        knowledge_cutoff=ctx.as_of,
        payload={
            "as_of": ctx.as_of.isoformat(),
            "personal": personal.model_dump(mode="json"),
            "book": [p.model_dump(mode="json") for p in ctx.portfolio.positions],
            "cash": ctx.portfolio.cash,
            "nav": ctx.portfolio.nav,
            "theses": [
                {
                    "security_id": t.security_id,
                    "proposed_weight": t.proposed_weight,
                    "sector": t.sector,
                    "entry_reasonable": t.entry_reasonable,
                    "tax_notes": t.tax_notes,
                    "claim": t.claim,
                }
                for t in theses
            ],
        },
    )
    return llm.complete(req).output


def thesis_is_tradable(thesis: Thesis) -> bool:
    if not thesis.security_id:
        return False
    if thesis.entry_reasonable is False:
        return False
    plan = thesis.exit_plan
    if plan is None:
        return False
    if plan.kind == ExitKind.EVENT_TRIGGER and not (plan.event_trigger or "").strip():
        return False
    if plan.kind == ExitKind.LIMIT_PRICE and plan.limit_price is None:
        return False
    return True


def construct_balanced_targets(
    theses: list[Thesis],
    *,
    candidates: set[str],
    personal: PersonalInvestmentContext,
    max_weight: float,
    allocations: list[dict[str, Any]] | None = None,
) -> tuple[list[TargetPosition], dict[str, Any]]:
    """Clip LLM weights to the PIT candidate set, name cap, and sector caps."""
    by_id = {t.security_id: t for t in theses if t.security_id}
    rows = allocations or [
        {"security_id": t.security_id, "weight": t.proposed_weight or 0.0, "tax_notes": t.tax_notes}
        for t in theses
    ]
    positions: list[TargetPosition] = []
    sector_used: dict[str, float] = {}
    skipped: list[str] = []
    dropped_invented: list[str] = []
    for row in rows:
        sid = row.get("security_id")
        if not sid:
            continue
        if sid not in candidates:
            dropped_invented.append(sid)
            continue
        thesis = by_id.get(sid)
        if thesis is None or not thesis_is_tradable(thesis):
            skipped.append(sid)
            continue
        proposed = row.get("weight")
        if proposed is None:
            proposed = thesis.proposed_weight or 0.0
        weight = min(max_weight, float(proposed))
        if weight <= 0:
            skipped.append(sid)
            continue
        sector = thesis.sector or "unknown"
        cap = personal.sector_caps.get(sector)
        if cap is not None:
            remaining = cap - sector_used.get(sector, 0.0)
            weight = min(weight, remaining)
        if weight <= 1e-9:
            skipped.append(sid)
            continue
        sector_used[sector] = sector_used.get(sector, 0.0) + weight
        positions.append(
            TargetPosition(
                security_id=sid,
                weight=weight,
                thesis_ids=[thesis.thesis_id],
                sector=thesis.sector,
                entry_limit_price=thesis.entry_limit_price,
                exit_plan=thesis.exit_plan,
                tax_notes=row.get("tax_notes") or thesis.tax_notes,
            )
        )
    return positions, {"skipped": skipped, "dropped_invented": dropped_invented, "sector_used": sector_used}


def overlay_congress_candidates(
    *,
    ctx: StrategyContext,
    signals: list[Signal],
    scored: dict[str, float],
    llm: LLMProvider,
    personal: PersonalInvestmentContext,
    strategy_id: str,
    strategy_version: str,
    max_weight: float,
    model: str = "replay-model",
    provider: str = "frozen",
) -> tuple[list[Thesis], list[TargetPosition], dict[str, Any]]:
    theses: list[Thesis] = []
    for security_id, score in scored.items():
        theses.append(
            research_one_candidate(
                security_id=security_id,
                congress_score=score,
                signals=signals,
                ctx=ctx,
                llm=llm,
                personal=personal,
                strategy_id=strategy_id,
                strategy_version=strategy_version,
                model=model,
                provider=provider,
            )
        )
    balance = request_tax_balance(
        theses=theses, ctx=ctx, llm=llm, personal=personal, model=model, provider=provider
    )
    positions, clip = construct_balanced_targets(
        theses,
        candidates=set(scored),
        personal=personal,
        max_weight=max_weight,
        allocations=balance.get("allocations"),
    )
    diagnostics = {
        "candidates": list(scored),
        "researched": [t.security_id for t in theses],
        "balance_notes": balance.get("balance_notes"),
        **clip,
    }
    return theses, positions, diagnostics


def exit_fields(plan: ExitPlan | None) -> tuple[str | None, float | None]:
    if plan is None:
        return None, None
    trigger = plan.event_trigger if plan.kind == ExitKind.EVENT_TRIGGER else None
    return trigger, plan.limit_price
