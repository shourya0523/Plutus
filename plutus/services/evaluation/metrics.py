from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from plutus.domain.enums import DatasetQuality
from plutus.domain.models import Experiment, PortfolioSnapshot


def _nav_series(snapshots: list[PortfolioSnapshot]) -> pd.Series:
    return pd.Series({s.as_of: s.nav for s in snapshots}).sort_index()


def portfolio_metrics(
    snapshots: list[PortfolioSnapshot],
    *,
    benchmark: pd.Series | None = None,
    turnover: float = 0.0,
    costs: float = 0.0,
) -> dict[str, float]:
    nav = _nav_series(snapshots)
    rets = nav.pct_change().dropna()
    if rets.empty:
        return {"cagr": 0.0, "vol": 0.0, "sharpe": 0.0}
    periods = 252
    mean = float(rets.mean())
    vol = float(rets.std(ddof=1) or 0.0)
    cagr = float((nav.iloc[-1] / nav.iloc[0]) ** (periods / max(len(rets), 1)) - 1) if nav.iloc[0] else 0.0
    downside = rets[rets < 0]
    down_vol = float(downside.std(ddof=1) or 0.0)
    sharpe = (mean / vol) * math.sqrt(periods) if vol else 0.0
    sortino = (mean / down_vol) * math.sqrt(periods) if down_vol else 0.0
    roll_max = nav.cummax()
    dd = nav / roll_max - 1
    max_dd = float(dd.min())
    calmar = (cagr / abs(max_dd)) if max_dd else 0.0
    dd_duration = int((dd < 0).astype(int).groupby((dd >= 0).astype(int).cumsum()).sum().max() or 0)
    hit = float((rets > 0).mean())
    wins = rets[rets > 0]
    losses = rets[rets < 0]
    out = {
        "cagr": cagr,
        "vol": vol * math.sqrt(periods),
        "sharpe": sharpe,
        "sortino": sortino,
        "calmar": calmar,
        "max_drawdown": max_dd,
        "drawdown_duration": float(dd_duration),
        "hit_rate": hit,
        "avg_win": float(wins.mean()) if len(wins) else 0.0,
        "avg_loss": float(losses.mean()) if len(losses) else 0.0,
        "turnover": turnover,
        "costs": costs,
        "tail_loss": float(np.percentile(rets, 5)) if len(rets) else 0.0,
        "gross_exposure": snapshots[-1].gross_exposure,
        "net_exposure": snapshots[-1].net_exposure,
    }
    if benchmark is not None and len(benchmark):
        aligned = rets.align(benchmark.pct_change().dropna(), join="inner")
        if len(aligned[0]) > 2:
            cov = float(np.cov(aligned[0], aligned[1])[0, 1])
            var_b = float(aligned[1].var())
            beta = cov / var_b if var_b else 0.0
            alpha = float(aligned[0].mean() - beta * aligned[1].mean())
            te = float((aligned[0] - aligned[1]).std())
            out.update({"beta": beta, "alpha": alpha, "tracking_error": te})
    return out


def signal_metrics(forward_returns: list[float]) -> dict[str, float]:
    if not forward_returns:
        return {"ic": 0.0, "hit_rate": 0.0}
    arr = np.array(forward_returns)
    # dummy IC vs rank order
    ranks = np.arange(len(arr))
    if arr.std() == 0:
        ic = 0.0
    else:
        ic = float(np.corrcoef(ranks, arr)[0, 1])
    return {"ic": ic, "hit_rate": float((arr > 0).mean()), "mean_forward": float(arr.mean())}


def export_parquet(snapshots: list[PortfolioSnapshot], path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame([{"as_of": s.as_of.isoformat(), "nav": s.nav, "cash": s.cash} for s in snapshots])
    df.to_parquet(path)
    return path


def duckdb_scan_nav(path: Path) -> float:
    import duckdb

    con = duckdb.connect()
    last = con.execute(f"SELECT nav FROM read_parquet('{path.as_posix()}') ORDER BY as_of DESC LIMIT 1").fetchone()
    return float(last[0]) if last else 0.0


def register_experiment(**kwargs: Any) -> Experiment:
    quality = kwargs.get("dataset_quality", DatasetQuality.FIXTURE)
    if quality == DatasetQuality.SMOKE:
        kwargs.setdefault("notes", "SMOKE dataset — not a production-quality claim")
    return Experiment(**kwargs)
