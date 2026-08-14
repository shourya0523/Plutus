from __future__ import annotations

from datetime import datetime
from typing import Any, Protocol, runtime_checkable

from pydantic import BaseModel, Field

from plutus.providers.object_store.store import ObjectStore


class Filing13F(BaseModel):
    accession: str
    cik: str
    manager_name: str
    period_of_report: datetime
    filed_at: datetime
    holdings: list[dict[str, Any]] = Field(default_factory=list)


@runtime_checkable
class InstitutionalDisclosureProvider(Protocol):
    def discover_13f_filings(self, since: datetime) -> list[str]: ...

    def fetch_13f(self, accession: str) -> bytes: ...

    def normalize_holdings(self, raw: bytes, *, filed_at: datetime, period_of_report: datetime) -> Filing13F: ...


class EdgarTools13FProvider:
    """Wraps edgartools. Live EDGAR is @network; fixtures use normalize_holdings."""

    def __init__(self, store: ObjectStore | None = None, user_agent: str = "PlutusPersonalResearch/0.1") -> None:
        self.store = store
        self.user_agent = user_agent

    def discover_13f_filings(self, since: datetime) -> list[str]:
        return []

    def fetch_13f(self, accession: str) -> bytes:
        raise NotImplementedError("live EDGAR fetch is @network")

    def normalize_holdings(
        self,
        raw: bytes,
        *,
        filed_at: datetime,
        period_of_report: datetime,
        accession: str = "0000000000-00-000000",
        cik: str = "0000000000",
        manager_name: str = "Unknown",
    ) -> Filing13F:
        import json

        if self.store:
            self.store.put(f"sec/{accession}.json", raw, content_type="application/json")
        data = json.loads(raw.decode("utf-8"))
        return Filing13F(
            accession=data.get("accession", accession),
            cik=data.get("cik", cik),
            manager_name=data.get("manager_name", manager_name),
            period_of_report=period_of_report,
            filed_at=filed_at,
            holdings=data.get("holdings", []),
        )


def assert_knowledge_is_filed_at(filing: Filing13F, as_of: datetime) -> bool:
    """period_of_report is NOT knowledge time."""
    return filing.filed_at <= as_of
