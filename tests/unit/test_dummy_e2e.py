from __future__ import annotations

from datetime import datetime

from plutus.providers.market_data.protocol import StubMarketDataView
from plutus.services.knowledge.view import InMemoryKnowledgeView
from plutus.services.portfolio.accounting import empty_portfolio
from plutus.services.strategy_runner.runner import StrategyRunner
from plutus.strategies.dummy.strategy import DummyEqualWeightStrategy
from plutus.strategy_sdk.clock import FrozenClock


def test_dummy_strategy_determinism() -> None:
    as_of = datetime.fromisoformat("2024-01-02T00:00:00+00:00")
    clock = FrozenClock(as_of)
    prices = {"TEST": 100.0}
    market = StubMarketDataView(prices, as_of=as_of)
    knowledge = InMemoryKnowledgeView()
    portfolio = empty_portfolio(as_of, 100_000.0)
    strategy = DummyEqualWeightStrategy("TEST")

    r1, p1, l1 = StrategyRunner(strategy, prices=prices).run(
        as_of=clock.now(), knowledge=knowledge, market=market, portfolio=portfolio
    )
    r2, p2, l2 = StrategyRunner(strategy, prices=prices).run(
        as_of=clock.now(), knowledge=knowledge, market=market, portfolio=portfolio
    )
    assert r1.target_portfolio.positions[0].security_id == "TEST"
    assert r1.target_portfolio.positions[0].weight == r2.target_portfolio.positions[0].weight
    assert p1.positions[0].security_id == "TEST"
    assert abs(p1.nav - 100_000.0) < 1e-6
    assert l1[0].execution_summary["fills"] == 1
    assert p1.positions[0].quantity == p2.positions[0].quantity


def test_dummy_e2e_creates_fill_and_decision_log() -> None:
    as_of = datetime.fromisoformat("2024-01-02T00:00:00+00:00")
    prices = {"TEST": 50.0}
    run, port, logs = StrategyRunner(DummyEqualWeightStrategy("TEST"), prices=prices).run(
        as_of=as_of,
        knowledge=InMemoryKnowledgeView(),
        market=StubMarketDataView(prices, as_of=as_of),
        portfolio=empty_portfolio(as_of, 10_000.0),
    )
    assert run.strategy_id == "dummy"
    assert port.positions[0].quantity == 200.0
    assert logs[0].what_changed == "strategy_evaluate"
