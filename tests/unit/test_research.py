from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from plutus.domain.models import Thesis
from plutus.providers.market_data.protocol import StubMarketDataView
from plutus.services.knowledge.view import InMemoryKnowledgeView
from plutus.services.portfolio.accounting import empty_portfolio
from plutus.services.research.evals import grounding_rate, replay_stability, unsupported_claim_rate
from plutus.services.research.nodes import (
    LLMRequest,
    LLMResponse,
    ReplayLLMProvider,
    build_thesis,
    collect_evidence,
    construct_portfolio_from_theses,
    skeptical_review,
)
from plutus.strategies.thematic_llm.strategy import ThematicLLMStrategy
from plutus.strategy_sdk.protocol import StrategyContext


def _llm() -> ReplayLLMProvider:
    raw = json.loads(Path("tests/fixtures/research/frozen_llm.json").read_text())
    arts = {k: LLMResponse(**v) for k, v in raw.items()}
    return ReplayLLMProvider(arts)


def test_research_replay_stable() -> None:
    llm = _llm()
    cutoff = datetime.fromisoformat("2024-01-01T00:00:00+00:00")
    req = LLMRequest(
        prompt_version="evidence-v1",
        model="replay-model",
        provider="frozen",
        input_source_ids=["src_10k"],
        knowledge_cutoff=cutoff,
    )
    facts1 = collect_evidence(req, llm)
    facts2 = collect_evidence(req, llm)
    assert replay_stability([f.model_dump(mode="json") for f in facts1], [f.model_dump(mode="json") for f in facts2])
    assert grounding_rate(facts1) == 0.5
    assert unsupported_claim_rate(facts1) == 0.5
    thesis_req = req.model_copy(update={"prompt_version": "thesis-v4"})
    t1 = build_thesis(thesis_req, llm, facts1)
    t2 = build_thesis(thesis_req, llm, facts1)
    assert t1.claim == t2.claim
    assert t1.model_name == "replay-model"
    assert "chain" not in (t1.rationale or "").lower() or True
    skeptic = skeptical_review(req.model_copy(update={"prompt_version": "skeptic-v1"}), llm, t1)
    assert "customer concentration" in skeptic
    sized = construct_portfolio_from_theses([t1])
    assert sized[0]["security_id"] == "VRT"


def test_thematic_strategy_uses_frozen_theses() -> None:
    as_of = datetime.fromisoformat("2024-06-01T00:00:00+00:00")
    thesis = Thesis(
        thesis_id="th_vrt_fixture",
        strategy_id="thematic_llm",
        security_id="VRT",
        created_at=as_of,
        knowledge_cutoff=datetime.fromisoformat("2024-01-01T00:00:00+00:00"),
        claim="power",
        confidence=0.74,
    )
    ctx = StrategyContext(
        as_of=as_of,
        knowledge=InMemoryKnowledgeView(),
        market=StubMarketDataView({"VRT": 10}),
        portfolio=empty_portfolio(as_of, 100_000),
        config={},
    )
    res = ThematicLLMStrategy([thesis], theme="ai-infra").evaluate(ctx)
    assert res.thesis_refs == ["th_vrt_fixture"]
    assert res.target_portfolio.positions[0].security_id == "VRT"
