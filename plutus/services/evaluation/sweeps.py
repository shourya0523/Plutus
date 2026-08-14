from __future__ import annotations

from collections.abc import Callable
from itertools import product
from typing import Any

from plutus.domain.enums import DatasetQuality, ExperimentStatus
from plutus.domain.models import Experiment
from plutus.services.backtest.engine import BacktestEngine
from plutus.services.evaluation.metrics import portfolio_metrics, register_experiment


def walk_forward_windows(dates: list, train_frac: float = 0.7) -> tuple[list, list]:
    cut = max(1, int(len(dates) * train_frac))
    return dates[:cut], dates[cut:]


def parameter_sweep(
    builder: Callable[[dict[str, Any]], Any],
    grid: dict[str, list[Any]],
    *,
    market: Any,
    knowledge: Any,
    dates: list,
    hypothesis: str,
    strategy_id: str,
) -> list[Experiment]:
    keys = list(grid)
    experiments: list[Experiment] = []
    train, holdout = walk_forward_windows(dates)
    for values in product(*[grid[k] for k in keys]):
        params = dict(zip(keys, values, strict=True))
        strategy = builder(params)
        engine = BacktestEngine(strategy, market, knowledge)
        train_res = engine.run(train)
        hold_res = engine.run(holdout) if holdout else train_res
        train_m = portfolio_metrics(train_res["snapshots"])
        hold_m = portfolio_metrics(hold_res["snapshots"])
        exp = register_experiment(
            hypothesis=hypothesis,
            strategy_id=strategy_id,
            strategy_version=getattr(strategy, "version", "0"),
            dataset_snapshot="fixtures/market/bars.csv",
            dataset_quality=DatasetQuality.FIXTURE,
            parameters=params,
            seed=1234,
            metrics={
                "in_sample": train_m,
                "out_of_sample": hold_m,
                "deflated_sharpe_note": "placeholder — do not select max IS Sharpe",
            },
            status=ExperimentStatus.COMPLETED,
            notes="failed variants are retained; max Sharpe is not auto-selected",
        )
        experiments.append(exp)
    # do not pick a winner
    return experiments
