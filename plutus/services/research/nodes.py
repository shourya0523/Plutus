from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Protocol, runtime_checkable

from pydantic import BaseModel, Field

from plutus.domain.enums import ExitKind
from plutus.domain.ids import new_id
from plutus.domain.models import ExitPlan, Fact, Thesis


class LLMRequest(BaseModel):
    prompt_version: str
    model: str
    provider: str
    input_source_ids: list[str] = Field(default_factory=list)
    knowledge_cutoff: datetime
    payload: dict[str, Any] = Field(default_factory=dict)


class LLMResponse(BaseModel):
    output: dict[str, Any]
    rationale: str = ""
    tokens: int | None = None
    cost_usd: float | None = None


@runtime_checkable
class LLMProvider(Protocol):
    def complete(self, req: LLMRequest) -> LLMResponse: ...


class ReplayLLMProvider:
    """CI path: replay frozen artifacts. Never calls a live model."""

    def __init__(self, artifacts: dict[str, LLMResponse]) -> None:
        self.artifacts = artifacts

    @classmethod
    def from_json_path(cls, path: Path | str) -> ReplayLLMProvider:
        raw = json.loads(Path(path).read_text())
        return cls({k: LLMResponse(**v) for k, v in raw.items()})

    def complete(self, req: LLMRequest) -> LLMResponse:
        sid = req.payload.get("security_id")
        keys = []
        if sid:
            keys.append(f"{req.prompt_version}:{req.model}:{sid}")
        keys.append(f"{req.prompt_version}:{req.model}")
        for key in keys:
            if key in self.artifacts:
                return self.artifacts[key]
        raise KeyError(f"missing frozen artifact {keys}")


def parse_exit_plan(raw: Any) -> ExitPlan | None:
    """LLM overlay may omit or malform an exit; missing plan means skip, not invent."""
    if raw is None:
        return None
    if isinstance(raw, ExitPlan):
        return raw
    if not isinstance(raw, dict):
        return None
    kind = raw.get("kind")
    if kind is None:
        return None
    try:
        parsed_kind = ExitKind(kind)
    except ValueError:
        return None
    plan = ExitPlan(
        kind=parsed_kind,
        event_trigger=raw.get("event_trigger"),
        limit_price=raw.get("limit_price"),
        rationale=raw.get("rationale"),
    )
    if plan.kind == ExitKind.EVENT_TRIGGER and not (plan.event_trigger or "").strip():
        return None
    if plan.kind == ExitKind.LIMIT_PRICE and plan.limit_price is None:
        return None
    return plan


def collect_evidence(req: LLMRequest, llm: LLMProvider) -> list[Fact]:
    resp = llm.complete(req.model_copy(update={"prompt_version": req.prompt_version or "evidence-v1"}))
    facts = []
    for item in resp.output.get("facts", []):
        facts.append(
            Fact(
                source_id=item.get("source_id", "src_unknown"),
                claim=item["claim"],
                knowledge_cutoff=req.knowledge_cutoff,
                citation=item.get("citation"),
                supported=item.get("supported", True),
            )
        )
    return facts


def build_thesis(req: LLMRequest, llm: LLMProvider, facts: list[Fact]) -> Thesis:
    resp = llm.complete(req)
    o = resp.output
    return Thesis(
        thesis_id=o.get("thesis_id") or new_id("thesis"),
        strategy_id=o.get("strategy_id"),
        strategy_version=o.get("strategy_version"),
        security_id=o.get("security_id"),
        created_at=req.knowledge_cutoff,
        knowledge_cutoff=req.knowledge_cutoff,
        claim=o["claim"],
        horizon_days=o.get("horizon_days"),
        catalysts=o.get("catalysts", []),
        drivers=o.get("drivers", []),
        counterarguments=o.get("counterarguments", []),
        falsifiers=o.get("falsifiers", []),
        scenario_return=o.get("scenario_return", {}),
        confidence=o.get("confidence"),
        source_ids=req.input_source_ids,
        model_provider=req.provider,
        model_name=req.model,
        prompt_version=req.prompt_version,
        rationale=resp.rationale,
        news_summary=o.get("news_summary"),
        fundamental_link=o.get("fundamental_link"),
        sector=o.get("sector"),
        proposed_weight=o.get("proposed_weight"),
        entry_limit_price=o.get("entry_limit_price"),
        entry_reasonable=o.get("entry_reasonable"),
        tax_notes=o.get("tax_notes"),
        exit_plan=parse_exit_plan(o.get("exit_plan")),
    )


def skeptical_review(req: LLMRequest, llm: LLMProvider, thesis: Thesis) -> list[str]:
    resp = llm.complete(req)
    points = resp.output.get("counterarguments", [])
    # mandate: do not just copy the original wording
    original = set(thesis.counterarguments)
    return [p for p in points if p not in original] or points


def quant_verify(req: LLMRequest, llm: LLMProvider) -> dict[str, Any]:
    return llm.complete(req).output


def construct_portfolio_from_theses(theses: list[Thesis], *, max_weight: float = 0.1) -> list[dict[str, Any]]:
    """Does not browse or invent evidence."""
    out = []
    for t in theses:
        if not t.security_id:
            continue
        w = min(max_weight, (t.confidence or 0.5) * max_weight / 0.5)
        out.append({"security_id": t.security_id, "weight": w, "thesis_id": t.thesis_id})
    return out
