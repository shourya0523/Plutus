from __future__ import annotations

from datetime import datetime
from typing import Any, Protocol, runtime_checkable

from pydantic import BaseModel, Field

from plutus.domain.ids import new_id
from plutus.domain.models import Fact, Thesis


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

    def complete(self, req: LLMRequest) -> LLMResponse:
        key = f"{req.prompt_version}:{req.model}"
        if key not in self.artifacts:
            raise KeyError(f"missing frozen artifact {key}")
        return self.artifacts[key]


class LiveLLMProvider:
    def complete(self, req: LLMRequest) -> LLMResponse:
        raise NotImplementedError("live LLM skipped in CI")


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
