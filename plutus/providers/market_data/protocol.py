from __future__ import annotations

from datetime import date, datetime
from typing import Protocol, runtime_checkable

from pydantic import BaseModel


class Bar(BaseModel):
    symbol: str
    ts: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float = 0.0
    adjusted_close: float | None = None


class Quote(BaseModel):
    symbol: str
    ts: datetime
    bid: float | None = None
    ask: float | None = None
    last: float


class CorporateAction(BaseModel):
    symbol: str
    ts: date
    kind: str
    factor: float = 1.0
    amount: float = 0.0


@runtime_checkable
class MarketDataProvider(Protocol):
    def bars(self, symbol: str, start: datetime, end: datetime) -> list[Bar]: ...

    def quotes(self, symbol: str, at: datetime | None = None) -> Quote: ...

    def corporate_actions(self, symbol: str) -> list[CorporateAction]: ...

    def trading_calendar(self, start: date, end: date) -> list[date]: ...

    def last_price(self, symbol: str, as_of: datetime) -> float: ...


class StubMarketDataView:
    def __init__(self, prices: dict[str, float], *, as_of: datetime | None = None) -> None:
        self.prices = prices
        self.as_of = as_of

    def last_price(self, symbol: str, as_of: datetime | None = None) -> float:
        if symbol not in self.prices:
            raise KeyError(symbol)
        return self.prices[symbol]

    def bars(self, symbol: str, start: datetime, end: datetime) -> list[Bar]:
        px = self.last_price(symbol)
        ts = self.as_of or end
        return [Bar(symbol=symbol, ts=ts, open=px, high=px, low=px, close=px, adjusted_close=px)]

    def quotes(self, symbol: str, at: datetime | None = None) -> Quote:
        px = self.last_price(symbol)
        return Quote(symbol=symbol, ts=at or datetime.now(), last=px)

    def corporate_actions(self, symbol: str) -> list[CorporateAction]:
        return []

    def trading_calendar(self, start: date, end: date) -> list[date]:
        days: list[date] = []
        cur = start
        while cur <= end:
            if cur.weekday() < 5:
                days.append(cur)
            cur = date.fromordinal(cur.toordinal() + 1)
        return days
