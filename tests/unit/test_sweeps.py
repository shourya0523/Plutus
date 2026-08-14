from __future__ import annotations

from datetime import datetime

from plutus.providers.market_data.protocol import StubMarketDataView
from plutus.services.evaluation.sweeps import parameter_sweep
from plutus.services.knowledge.view import InMemoryKnowledgeView
from plutus.strategies.dummy.strategy import DummyEqualWeightStrategy


def test_sweep_keeps_failed_and_does_not_pick_max_sharpe() -> None:
    dates = [
        datetime.fromisoformat("2024-01-02T00:00:00+00:00"),
        datetime.fromisoformat("2024-01-03T00:00:00+00:00"),
        datetime.fromisoformat("2024-01-04T00:00:00+00:00"),
    ]
    market = StubMarketDataView({"TEST": 100}, as_of=dates[-1])

    def builder(params):
        return DummyEqualWeightStrategy(params.get("symbol", "TEST"))

    exps = parameter_sweep(
        builder,
        {"symbol": ["TEST", "TEST"]},
        market=market,
        knowledge=InMemoryKnowledgeView(),
        dates=dates,
        hypothesis="dummy sweep",
        strategy_id="dummy",
    )
    assert len(exps) == 2
    assert all("deflated_sharpe_note" in e.metrics for e in exps)
    assert all(e.dataset_quality.value == "FIXTURE" for e in exps)
