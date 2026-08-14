from __future__ import annotations

from datetime import datetime

from plutus.domain.enums import DatasetQuality
from plutus.providers.market_data.protocol import Bar, CorporateAction, Quote


class YahooSmokeProvider:
    """Optional network smoke. Must tag experiments dataset_quality=SMOKE."""

    quality = DatasetQuality.SMOKE

    def bars(self, symbol: str, start: datetime, end: datetime) -> list[Bar]:
        raise NotImplementedError("yahoo smoke is @network")

    def quotes(self, symbol: str, at: datetime | None = None) -> Quote:
        raise NotImplementedError("yahoo smoke is @network")

    def corporate_actions(self, symbol: str) -> list[CorporateAction]:
        return []

    def trading_calendar(self, start, end):
        return []

    def last_price(self, symbol: str, as_of: datetime) -> float:
        raise NotImplementedError("yahoo smoke is @network")
