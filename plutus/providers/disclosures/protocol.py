from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime
from typing import Protocol, runtime_checkable

from pydantic import BaseModel, Field

from plutus.domain.enums import ParseStatus, SourceKind
from plutus.domain.models import DisclosureTransaction, RawDocument


class RawFilingRef(BaseModel):
    source: SourceKind
    filing_id: str
    doc_id: str | None = None
    raw_url: str | None = None
    filing_year: int | None = None
    filing_type: str = "PTR"
    source_reported_filing_date: datetime | None = None


class RawFiling(BaseModel):
    ref: RawFilingRef
    payload: bytes
    content_type: str = "application/pdf"
    sha256: str | None = None


class ParsedDisclosure(BaseModel):
    filing: RawFilingRef
    parse_status: ParseStatus
    parser_version: str
    transactions: list[DisclosureTransaction] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    raw_document: RawDocument | None = None


@runtime_checkable
class DisclosureProvider(Protocol):
    def discover_filings(self, since: datetime) -> Iterable[RawFilingRef]: ...

    def fetch_filing(self, ref: RawFilingRef) -> RawFiling: ...

    def parse_filing(self, raw: RawFiling) -> ParsedDisclosure: ...
