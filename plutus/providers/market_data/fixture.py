from __future__ import annotations

from datetime import UTC, date, datetime
from pathlib import Path

import pandas as pd

from plutus.domain.enums import DatasetQuality
from plutus.providers.market_data.protocol import Bar, CorporateAction, Quote


class FixtureMarketDataProvider:
    """Immutable CI market data. dataset_quality=FIXTURE."""

    quality = DatasetQuality.FIXTURE

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.df = pd.read_csv(self.path, parse_dates=["ts"])
        self.df["ts"] = pd.to_datetime(self.df["ts"], utc=True)
        if "survivorship_complete" not in self.df.columns:
            self.df["survivorship_complete"] = False

    def bars(self, symbol: str, start: datetime, end: datetime) -> list[Bar]:
        sub = self.df[(self.df["symbol"] == symbol) & (self.df["ts"] >= start) & (self.df["ts"] <= end)]
        out = []
        for _, r in sub.iterrows():
            px = float(r["close"])
            adj = float(r["adjusted_close"]) if "adjusted_close" in r and pd.notna(r["adjusted_close"]) else px
            out.append(
                Bar(
                    symbol=symbol,
                    ts=pd.Timestamp(r["ts"]).to_pydatetime(),
                    open=float(r.get("open", px)),
                    high=float(r.get("high", px)),
                    low=float(r.get("low", px)),
                    close=px,
                    volume=float(r.get("volume", 0)),
                    adjusted_close=adj,
                )
            )
        return out

    def quotes(self, symbol: str, at: datetime | None = None) -> Quote:
        bars = self.bars(symbol, datetime(1970, 1, 1, tzinfo=UTC), at or datetime(2100, 1, 1, tzinfo=UTC))
        last = bars[-1]
        return Quote(symbol=symbol, ts=last.ts, last=last.close)

    def corporate_actions(self, symbol: str) -> list[CorporateAction]:
        if "split_factor" not in self.df.columns:
            return []
        acts = []
        sub = self.df[(self.df["symbol"] == symbol) & (self.df["split_factor"].fillna(1) != 1)]
        for _, r in sub.iterrows():
            acts.append(
                CorporateAction(
                    symbol=symbol,
                    ts=pd.Timestamp(r["ts"]).date(),
                    kind="split",
                    factor=float(r["split_factor"]),
                )
            )
        return acts

    def trading_calendar(self, start: date, end: date) -> list[date]:
        days = sorted({pd.Timestamp(ts).date() for ts in self.df["ts"]})
        return [d for d in days if start <= d <= end]

    def last_price(self, symbol: str, as_of: datetime) -> float:
        bars = self.bars(symbol, datetime(1970, 1, 1, tzinfo=UTC), as_of)
        if not bars:
            raise KeyError(symbol)
        return bars[-1].adjusted_close or bars[-1].close

    def warns_survivorship(self) -> bool:
        return not bool(self.df["survivorship_complete"].all())
