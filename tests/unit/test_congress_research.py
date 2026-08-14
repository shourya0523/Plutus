from __future__ import annotations

from datetime import datetime
from pathlib import Path

from plutus.domain.enums import (
    AccountType,
    ExitKind,
    KnowledgeTimeQuality,
    OrderSide,
    OwnerType,
    RiskDecisionKind,
    SourceKind,
    TransactionType,
)
from plutus.domain.models import (
    DisclosureTransaction,
    ObservationTimestamps,
    OrderIntent,
    PersonalInvestmentContext,
    TargetPortfolio,
    TargetPosition,
)
from plutus.providers.llm.live import (
    OPENROUTER_CHAT_URL,
    LiveLLMProvider,
    llm_provider_from_env,
    openrouter_headers,
    resolve_openrouter_model,
)
from plutus.providers.market_data.fixture import FixtureMarketDataProvider
from plutus.providers.market_data.protocol import StubMarketDataView
from plutus.services.backtest.engine import BacktestEngine
from plutus.services.knowledge.view import InMemoryKnowledgeView
from plutus.services.portfolio.accounting import empty_portfolio, portfolio_diff
from plutus.services.research.nodes import LLMRequest, ReplayLLMProvider, parse_exit_plan
from plutus.services.research.overlay import (
    construct_balanced_targets,
    overlay_congress_candidates,
    thesis_is_tradable,
)
from plutus.services.risk.policy import research_risk_policy
from plutus.strategies.congress_purchase_follow.strategy import (
    CongressPurchaseFollowConfig,
    select_congress_candidates,
)
from plutus.strategies.congress_research.strategy import CongressResearchStrategy
from plutus.strategy_sdk.protocol import StrategyContext

FROZEN = Path("tests/fixtures/research/congress_overlay.json")
AS_OF = datetime.fromisoformat("2024-01-02T00:00:00+00:00")


def _tx(**kwargs) -> DisclosureTransaction:
    defaults = dict(
        source_kind=SourceKind.HOUSE_CLERK,
        filing_id="f1",
        document_id="d1",
        owner=OwnerType.SELF,
        asset_raw="NVIDIA",
        disclosed_ticker="NVDA",
        resolved_security_id="NVDA",
        transaction_type=TransactionType.PURCHASE,
        amount_min=15001,
        amount_max=50000,
        timestamps=ObservationTimestamps(
            first_seen_at=datetime.fromisoformat("2024-01-02T00:00:00+00:00"),
            published_at=datetime.fromisoformat("2024-01-02T00:00:00+00:00"),
            knowledge_time_quality=KnowledgeTimeQuality.EXACT_FIRST_SEEN,
        ),
    )
    defaults.update(kwargs)
    return DisclosureTransaction(**defaults)


def _personal() -> PersonalInvestmentContext:
    return PersonalInvestmentContext(
        account_type=AccountType.TAXABLE,
        mandate="personal long-term taxable account",
        sector_caps={"technology": 0.25},
        recently_sold=[],
    )


def _ctx(rows: list[DisclosureTransaction], prices: dict[str, float] | None = None) -> StrategyContext:
    prices = prices or {"NVDA": 50.0, "AAPL": 80.0, "AMD": 120.0}
    return StrategyContext(
        as_of=AS_OF,
        knowledge=InMemoryKnowledgeView(rows).at(AS_OF),
        market=StubMarketDataView(prices, as_of=AS_OF),
        portfolio=empty_portfolio(AS_OF, 100_000),
        config={"personal": _personal().model_dump(mode="json")},
    )


def _llm() -> ReplayLLMProvider:
    return ReplayLLMProvider.from_json_path(FROZEN)


def _rows() -> list[DisclosureTransaction]:
    return [
        _tx(),
        _tx(filing_id="f2", asset_raw="Apple", disclosed_ticker="AAPL", resolved_security_id="AAPL"),
        _tx(filing_id="f3", asset_raw="AMD", disclosed_ticker="AMD", resolved_security_id="AMD"),
    ]


def test_overlay_stays_inside_pit_candidates_and_attaches_exit() -> None:
    cfg = CongressPurchaseFollowConfig(min_reported_amount=15001)
    ctx = _ctx(_rows())
    signals, scored = select_congress_candidates(ctx, cfg)
    personal = _personal()
    theses, positions, diag = overlay_congress_candidates(
        ctx=ctx,
        signals=signals,
        scored=scored,
        llm=_llm(),
        personal=personal,
        strategy_id="congress_research",
        strategy_version="1",
        max_weight=cfg.max_position_weight,
    )
    by_id = {t.security_id: t for t in theses}
    expected, clip = construct_balanced_targets(
        theses,
        candidates=set(scored),
        personal=personal,
        max_weight=cfg.max_position_weight,
        allocations=[{"security_id": t.security_id, "weight": t.proposed_weight or 0.0} for t in theses if thesis_is_tradable(t)],
    )
    ids = {p.security_id for p in positions}
    assert set(scored) == {"NVDA", "AAPL", "AMD"}
    assert "TSLA" in diag["dropped_invented"]
    assert "AMD" in diag["skipped"]
    assert "TSLA" not in ids
    assert "AMD" not in ids
    assert by_id["NVDA"].exit_plan and by_id["NVDA"].exit_plan.kind == ExitKind.EVENT_TRIGGER
    assert by_id["AAPL"].exit_plan and by_id["AAPL"].exit_plan.kind == ExitKind.LIMIT_PRICE
    assert {p.security_id for p in expected} <= set(scored)
    nvda = next(p for p in positions if p.security_id == "NVDA")
    aapl = next(p for p in positions if p.security_id == "AAPL")
    assert nvda.exit_plan and nvda.exit_plan.event_trigger
    assert aapl.exit_plan and aapl.exit_plan.limit_price is not None
    assert nvda.tax_notes and aapl.entry_limit_price == by_id["AAPL"].entry_limit_price


def test_congress_research_strategy_replay() -> None:
    llm = _llm()
    strategy = CongressResearchStrategy(llm=llm, personal=_personal())
    res = strategy.evaluate(_ctx(_rows()))
    ids = {p.security_id for p in res.target_portfolio.positions}
    assert ids == {"NVDA", "AAPL"}
    assert res.thesis_refs
    intents = portfolio_diff(empty_portfolio(AS_OF, 100_000), res.target_portfolio)
    nvda_intent = next(i for i in intents if i.security_id == "NVDA")
    aapl_intent = next(i for i in intents if i.security_id == "AAPL")
    assert nvda_intent.thesis_ids
    assert nvda_intent.event_trigger
    assert aapl_intent.exit_limit_price is not None
    assert nvda_intent.tax_notes
    policy = research_risk_policy(_personal())
    priced = [i.model_copy(update={"last_price": 50.0 if i.security_id == "NVDA" else 80.0}) for i in intents]
    approved, decisions = policy.evaluate(priced, empty_portfolio(AS_OF, 100_000))
    assert approved
    assert all(d.decision != RiskDecisionKind.REJECTED for d in decisions)


def test_risk_rejects_chase_wash_sale_and_missing_exit() -> None:
    personal = PersonalInvestmentContext(
        account_type=AccountType.TAXABLE,
        recently_sold=[{"security_id": "MSFT", "sold_at": "2023-12-20T00:00:00+00:00"}],
        sector_caps={"technology": 0.25},
    )
    policy = research_risk_policy(personal)
    port = empty_portfolio(AS_OF, 10_000)
    chase = OrderIntent(
        security_id="NVDA",
        side=OrderSide.BUY,
        quantity=10,
        notional=1000,
        thesis_ids=["th_nvda_congress_overlay"],
        entry_limit_price=52.0,
        last_price=60.0,
        event_trigger="earnings miss",
        sector="technology",
    )
    wash = OrderIntent(
        security_id="MSFT",
        side=OrderSide.BUY,
        quantity=10,
        notional=1000,
        thesis_ids=["th_msft"],
        event_trigger="guidance cut",
    )
    no_exit = OrderIntent(
        security_id="AAPL",
        side=OrderSide.BUY,
        quantity=10,
        notional=1000,
        thesis_ids=["th_aapl_congress_overlay"],
    )
    _, decisions = policy.evaluate([chase, wash, no_exit], port)
    rules = {d.intent_id: d.rules_triggered for d in decisions}
    assert "entry_chase" in rules[chase.intent_id]
    assert "wash_sale_window" in rules[wash.intent_id]
    assert "missing_exit_plan" in rules[no_exit.intent_id]


def test_parse_exit_plan_requires_kind_payload() -> None:
    assert parse_exit_plan({"kind": "EVENT_TRIGGER"}) is None
    plan = parse_exit_plan({"kind": "LIMIT_PRICE", "limit_price": 10.0})
    assert plan is not None and plan.kind == ExitKind.LIMIT_PRICE


def test_live_llm_skipped_without_key(monkeypatch) -> None:
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.delenv("PLUTUS_LLM_LIVE", raising=False)
    provider = LiveLLMProvider(api_key="")
    try:
        provider.complete(
            LLMRequest(
                prompt_version="congress-thesis-v1",
                model="replay-model",
                provider="openrouter",
                knowledge_cutoff=AS_OF,
            )
        )
        raise AssertionError("expected skip")
    except NotImplementedError as exc:
        assert "live LLM skipped" in str(exc)
    replay = llm_provider_from_env(frozen_path=str(FROZEN))
    assert isinstance(replay, ReplayLLMProvider)


def test_live_llm_posts_to_openrouter(monkeypatch) -> None:
    captured: dict = {}

    class FakeResp:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict:
            return {
                "choices": [{"message": {"content": '{"claim": "x", "rationale": "y"}'}}],
                "usage": {"total_tokens": 9},
            }

    class FakeClient:
        def __init__(self, timeout: float | None = None) -> None:
            captured["timeout"] = timeout

        def __enter__(self):
            return self

        def __exit__(self, *args: object) -> None:
            return None

        def post(self, url: str, headers: dict | None = None, json: dict | None = None):
            captured["url"] = url
            captured["headers"] = headers
            captured["json"] = json
            return FakeResp()

    monkeypatch.setattr("plutus.providers.llm.live.httpx.Client", FakeClient)
    req = LLMRequest(
        prompt_version="congress-thesis-v1",
        model="replay-model",
        provider="openrouter",
        knowledge_cutoff=AS_OF,
    )
    resp = LiveLLMProvider(api_key="sk-or-test").complete(req)
    assert captured["url"] == OPENROUTER_CHAT_URL
    assert captured["json"]["model"] == resolve_openrouter_model(req.model)
    assert captured["headers"] == openrouter_headers("sk-or-test")
    assert resp.output["claim"] == "x"
    assert resp.rationale == "y"


def test_diff_copies_overlay_fields() -> None:
    plan = parse_exit_plan({"kind": "EVENT_TRIGGER", "event_trigger": "guidance cut"})
    target = TargetPortfolio(
        as_of=AS_OF,
        cash_weight=0.9,
        strategy_id="congress_research",
        strategy_version="1",
        positions=[
            TargetPosition(
                security_id="NVDA",
                weight=0.1,
                thesis_ids=["th_nvda_congress_overlay"],
                sector="technology",
                entry_limit_price=52.0,
                exit_plan=plan,
                tax_notes="new lot",
            )
        ],
    )
    intents = portfolio_diff(empty_portfolio(AS_OF, 100_000), target)
    assert intents[0].event_trigger == "guidance cut"
    assert intents[0].entry_limit_price == 52.0
    assert intents[0].tax_notes == "new lot"
    assert intents[0].thesis_ids == ["th_nvda_congress_overlay"]


def test_congress_research_backtest_replay() -> None:
    strategy = CongressResearchStrategy(llm=_llm(), personal=_personal())
    engine = BacktestEngine(
        strategy,
        FixtureMarketDataProvider("tests/fixtures/market/bars.csv"),
        InMemoryKnowledgeView(_rows()),
        cash=100_000,
        risk=research_risk_policy(_personal()),
        commission=1.0,
        slippage_bps=5,
    )
    result = engine.run([AS_OF])
    names = {p.security_id for p in result["runs"][0].target_portfolio.positions}
    assert names == {"NVDA", "AAPL"}
    assert result["fills"]
    held = {p.security_id for p in result["final"].positions}
    assert held == names
