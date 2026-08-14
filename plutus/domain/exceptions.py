from __future__ import annotations


class PlutusError(Exception):
    """Base error."""


class LiveTradingDisabled(PlutusError):
    """LIVE writes are structurally disabled until owner promotion + secrets."""


class UnsupportedInstrument(PlutusError):
    """Instrument is not on the allowlist or is unresolved."""


class StaleDataError(PlutusError):
    """Market or knowledge data is too old to trade on."""


class LookaheadError(PlutusError):
    """A historical view received a row after the knowledge cutoff."""
