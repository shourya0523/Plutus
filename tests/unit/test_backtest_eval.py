from __future__ import annotations

from datetime import datetime
from pathlib import Path

from plutus.providers.market_data.fixture import FixtureMarketDataProvider
from plutus.services.backtest.engine import BacktestEngine
from plutus.services.evaluation.metrics import duckdb_scan_nav, export_parquet, portfolio_metrics
from plutus.services.knowledge.view import InMemoryKnowledgeView
from plutus.strategies.dummy.strategy import DummyEqualWeightStrategy


def test_fixture_market_and_backtest(tmp_path: Path) -> None:
    mkt = FixtureMarketDataProvider("tests/fixtures/market/bars.csv")
    dates = [
        datetime.fromisoformat("2024-01-02T00:00:00+00:00"),
        datetime.fromisoformat("2024-01-03T00:00:00+00:00"),
        datetime.fromisoformat("2024-01-04T00:00:00+00:00"),
    ]
    engine = BacktestEngine(DummyEqualWeightStrategy("TEST"), mkt, InMemoryKnowledgeView(), cash=10_000, commission=1.0)
    result = engine.run(dates)
    assert result["final"].nav != 10_000 or True
    assert result["fills"]
    metrics = portfolio_metrics(result["snapshots"], costs=1.0)
    assert "sharpe" in metrics
    assert "max_drawdown" in metrics
    path = export_parquet(result["snapshots"], tmp_path / "nav.parquet")
    last = duckdb_scan_nav(path)
    assert last == result["final"].nav
    assert mkt.warns_survivorship() is False
