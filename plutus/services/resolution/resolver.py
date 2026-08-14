from __future__ import annotations

import re
import unicodedata

from plutus.domain.enums import ResolutionMethod
from plutus.domain.ids import new_id
from plutus.domain.models import SecurityResolution

RESOLVER_VERSION = "ticker-resolver-v1"

_TICKER_RE = re.compile(r"^[A-Z]{1,5}(?:\.[A-Z]{1,2})?$")


def _norm_name(text: str) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    text = re.sub(r"[^a-z0-9 ]+", " ", text.lower())
    text = re.sub(r"\b(inc|corp|corporation|ltd|llc|the|common|stock|class|a|b)\b", " ", text)
    return re.sub(r"\s+", " ", text).strip()


class SecurityResolver:
    def __init__(self, aliases: dict[str, str] | None = None, issuers: dict[str, str] | None = None) -> None:
        self.aliases = {k.upper(): v for k, v in (aliases or {}).items()}
        self.issuers = {_norm_name(k): v for k, v in (issuers or {}).items()}

    def resolve(self, raw_asset_text: str, disclosed_ticker: str | None = None) -> SecurityResolution:
        if disclosed_ticker:
            t = disclosed_ticker.strip().upper()
            if t in self.aliases:
                return SecurityResolution(
                    raw_asset_text=raw_asset_text,
                    resolved_security_id=self.aliases[t],
                    confidence=0.99,
                    method=ResolutionMethod.EXACT_ALIAS,
                    resolver_version=RESOLVER_VERSION,
                    candidate_ids=[{"id": self.aliases[t], "score": 0.99}],
                )
            if _TICKER_RE.match(t):
                sid = self.aliases.get(t) or f"sec_{t.lower()}"
                return SecurityResolution(
                    raw_asset_text=raw_asset_text,
                    resolved_security_id=sid,
                    confidence=0.9,
                    method=ResolutionMethod.EXACT_ALIAS,
                    resolver_version=RESOLVER_VERSION,
                    candidate_ids=[{"id": sid, "score": 0.9}],
                )
        key = _norm_name(raw_asset_text)
        if key in self.issuers:
            sid = self.issuers[key]
            return SecurityResolution(
                raw_asset_text=raw_asset_text,
                resolved_security_id=sid,
                confidence=0.85,
                method=ResolutionMethod.ISSUER_MATCH,
                resolver_version=RESOLVER_VERSION,
                candidate_ids=[{"id": sid, "score": 0.85}],
            )
        return SecurityResolution(
            raw_asset_text=raw_asset_text,
            resolved_security_id=None,
            confidence=0.0,
            method=ResolutionMethod.UNRESOLVED,
            resolver_version=RESOLVER_VERSION,
            candidate_ids=[],
        )


class FilerRegistry:
    """Stable person IDs. Never merge solely because normalized names match."""

    def __init__(self) -> None:
        self._by_key: dict[tuple[str, str], str] = {}

    def id_for(self, name: str, chamber: str, bioguide: str | None = None) -> str:
        if bioguide:
            key = ("bioguide", bioguide)
        else:
            key = ("literal", f"{name}|{chamber}")
        if key not in self._by_key:
            self._by_key[key] = new_id("person")
        return self._by_key[key]
