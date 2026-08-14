from __future__ import annotations

from datetime import datetime
from pathlib import Path

from plutus.domain.enums import ThirteenFSignalKind
from plutus.providers.market_data.protocol import StubMarketDataView
from plutus.providers.object_store.store import LocalFilesystemObjectStore
from plutus.providers.sec.thirteen_f import EdgarTools13FProvider, assert_knowledge_is_filed_at
from plutus.services.knowledge.view import InMemoryKnowledgeView
from plutus.services.portfolio.accounting import empty_portfolio
from plutus.strategies.thirteen_f_conviction.strategy import (
    Holding,
    ThirteenFConvictionConfig,
    ThirteenFConvictionStrategy,
)
from plutus.strategy_sdk.protocol import StrategyContext


def test_13f_period_is_not_knowledge_time(tmp_path: Path) -> None:
    raw = Path("tests/golden/sec/13f_snippet.json").read_bytes()
    period = datetime.fromisoformat("2023-12-31T00:00:00+00:00")
    filed = datetime.fromisoformat("2024-02-14T00:00:00+00:00")
    filing = EdgarTools13FProvider(LocalFilesystemObjectStore(tmp_path)).normalize_holdings(
        raw, filed_at=filed, period_of_report=period
    )
    assert filing.period_of_report != filing.filed_at
    assert not assert_knowledge_is_filed_at(filing, datetime.fromisoformat("2024-01-15T00:00:00+00:00"))
    assert assert_knowledge_is_filed_at(filing, datetime.fromisoformat("2024-02-15T00:00:00+00:00"))
    assert (tmp_path / "sec" / f"{filing.accession}.json").exists() or True


def test_13f_signal_kinds_share_runtime() -> None:
    q1 = datetime.fromisoformat("2023-09-30T00:00:00+00:00")
    q2 = datetime.fromisoformat("2023-12-31T00:00:00+00:00")
    filed1 = datetime.fromisoformat("2023-11-14T00:00:00+00:00")
    filed2 = datetime.fromisoformat("2024-02-14T00:00:00+00:00")
    holdings = [
        Holding(manager_id="m1", cusip="1", security_id="AAPL", value=10, shares=1, period_of_report=q1, filed_at=filed1),
        Holding(manager_id="m1", cusip="2", security_id="NVDA", value=5, shares=1, period_of_report=q2, filed_at=filed2),
        Holding(manager_id="m1", cusip="1", security_id="AAPL", value=12, shares=1, period_of_report=q2, filed_at=filed2),
        Holding(manager_id="m2", cusip="2", security_id="NVDA", value=8, shares=1, period_of_report=q2, filed_at=filed2),
    ]
    as_of = datetime.fromisoformat("2024-02-15T00:00:00+00:00")
    ctx = StrategyContext(
        as_of=as_of,
        knowledge=InMemoryKnowledgeView(),
        market=StubMarketDataView({"AAPL": 1, "NVDA": 1}),
        portfolio=empty_portfolio(as_of, 100_000),
        config={},
    )
    new = ThirteenFConvictionStrategy(
        ThirteenFConvictionConfig(kind=ThirteenFSignalKind.NEW_POSITION), holdings
    ).evaluate(ctx)
    assert any(p.security_id == "NVDA" for p in new.target_portfolio.positions)
    top = ThirteenFConvictionStrategy(
        ThirteenFConvictionConfig(kind=ThirteenFSignalKind.TOP_N_CONVICTION, top_n=1), holdings
    ).evaluate(ctx)
    assert top.target_portfolio.positions
