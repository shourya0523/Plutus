from __future__ import annotations

from datetime import datetime

from plutus.domain.enums import KnowledgeTimeQuality, OwnerType, SourceKind, TransactionType
from plutus.domain.models import DisclosureTransaction, ObservationTimestamps
from plutus.providers.market_data.protocol import StubMarketDataView
from plutus.services.knowledge.view import InMemoryKnowledgeView
from plutus.services.portfolio.accounting import empty_portfolio
from plutus.strategies.congress_consensus.strategy import CongressConsensusStrategy
from plutus.strategies.congress_purchase_follow.strategy import (
    CongressPurchaseFollowConfig,
    CongressPurchaseFollowStrategy,
)
from plutus.strategy_sdk.protocol import StrategyContext


def _tx(**kwargs) -> DisclosureTransaction:
    defaults = dict(
        source_kind=SourceKind.HOUSE_CLERK,
        filing_id="f1",
        document_id="d1",
        owner=OwnerType.SELF,
        asset_raw="NVIDIA",
        disclosed_ticker="NVDA",
        transaction_type=TransactionType.PURCHASE,
        amount_min=15001,
        amount_max=50000,
        timestamps=ObservationTimestamps(
            first_seen_at=datetime.fromisoformat("2026-06-23T00:00:00+00:00"),
            published_at=datetime.fromisoformat("2026-06-23T00:00:00+00:00"),
            knowledge_time_quality=KnowledgeTimeQuality.EXACT_FIRST_SEEN,
        ),
    )
    defaults.update(kwargs)
    return DisclosureTransaction(**defaults)


def test_purchase_follow_respects_knowledge_and_size() -> None:
    as_of = datetime.fromisoformat("2026-06-24T00:00:00+00:00")
    rows = [
        _tx(),
        _tx(filing_id="f2", disclosed_ticker="TINY", amount_min=1001, amount_max=15000),
    ]
    ctx = StrategyContext(
        as_of=as_of,
        knowledge=InMemoryKnowledgeView(rows).at(as_of),
        market=StubMarketDataView({"NVDA": 100}),
        portfolio=empty_portfolio(as_of, 100_000),
        config={},
    )
    res = CongressPurchaseFollowStrategy(CongressPurchaseFollowConfig(min_reported_amount=15001)).evaluate(ctx)
    ids = {p.security_id for p in res.target_portfolio.positions}
    assert "NVDA" in ids
    assert "TINY" not in ids


def test_consensus_needs_two_filers() -> None:
    as_of = datetime.fromisoformat("2026-06-24T00:00:00+00:00")
    rows = [
        _tx(filer_id="per_a"),
        _tx(filing_id="f2", filer_id="per_b"),
    ]
    ctx = StrategyContext(
        as_of=as_of,
        knowledge=InMemoryKnowledgeView(rows).at(as_of),
        market=StubMarketDataView({"NVDA": 100}),
        portfolio=empty_portfolio(as_of, 100_000),
        config={},
    )
    res = CongressConsensusStrategy().evaluate(ctx)
    assert res.target_portfolio.positions[0].security_id == "NVDA"
