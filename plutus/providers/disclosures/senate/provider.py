from __future__ import annotations

from datetime import datetime

from bs4 import BeautifulSoup

from plutus.domain.enums import ParseStatus, SourceKind
from plutus.domain.models import DisclosureTransaction, ObservationTimestamps, RawDocument
from plutus.providers.disclosures.house.provider import (
    _owner,
    _tx,
    parse_amount_range,
    parse_iso_date,
)
from plutus.providers.disclosures.protocol import ParsedDisclosure, RawFiling, RawFilingRef
from plutus.providers.object_store.store import ObjectStore

PARSER_VERSION = "senate-efd-v1"


class SenateHttpSession:
    """Isolated CSRF/session mechanics. Parsing never imports this for fixtures."""

    def __init__(self) -> None:
        self.csrf: str | None = None

    def fetch(self, url: str) -> bytes:
        raise NotImplementedError("live Senate eFD is @network only")


class SenateDisclosureProvider:
    def __init__(self, store: ObjectStore | None = None, session: SenateHttpSession | None = None) -> None:
        self.store = store
        self.session = session or SenateHttpSession()

    def discover_filings(self, since: datetime) -> list[RawFilingRef]:
        return []

    def fetch_filing(self, ref: RawFilingRef) -> RawFiling:
        payload = self.session.fetch(ref.raw_url or "")
        return RawFiling(ref=ref, payload=payload, content_type="text/html")

    def parse_filing(self, raw: RawFiling) -> ParsedDisclosure:
        html = raw.payload.decode("utf-8", errors="replace")
        txs = parse_senate_html(
            html,
            filing_id=raw.ref.filing_id,
            document_id=raw.ref.doc_id or raw.ref.filing_id,
        )
        status = ParseStatus.PARSED if txs else ParseStatus.PARTIAL
        raw_doc = None
        if self.store:
            key = f"senate/{raw.ref.filing_id}.html"
            meta = self.store.put(key, raw.payload, content_type="text/html")
            raw_doc = RawDocument(
                source_id=raw.ref.filing_id,
                object_key=key,
                sha256=meta["sha256"],
                content_type="text/html",
                parser_version=PARSER_VERSION,
                parse_status=status,
            )
        return ParsedDisclosure(
            filing=raw.ref,
            parse_status=status,
            parser_version=PARSER_VERSION,
            transactions=txs,
            raw_document=raw_doc,
        )


def parse_senate_html(
    html: str,
    *,
    filing_id: str,
    document_id: str,
    first_seen_at: datetime | None = None,
) -> list[DisclosureTransaction]:
    soup = BeautifulSoup(html, "lxml")
    table = soup.find("table")
    if table is None:
        return []
    headers = [th.get_text(" ", strip=True).lower().replace(" ", "_") for th in table.find_all("th")]
    txs: list[DisclosureTransaction] = []
    for i, tr in enumerate(table.find_all("tr")):
        cells = [td.get_text(" ", strip=True) for td in tr.find_all("td")]
        if not cells or len(cells) != len(headers):
            continue
        row = dict(zip(headers, cells, strict=False))
        asset = row.get("asset") or row.get("asset_name") or ""
        ticker = row.get("ticker") or None
        amount_raw = row.get("amount") or row.get("amount_range")
        amin, amax = parse_amount_range(amount_raw)
        warnings = []
        if not ticker:
            warnings.append("missing_ticker")
        txs.append(
            DisclosureTransaction(
                source_kind=SourceKind.SENATE_EFD,
                filing_id=filing_id,
                document_id=document_id,
                owner=_owner(row.get("owner")),
                asset_raw=asset,
                disclosed_ticker=ticker or None,
                transaction_type=_tx(row.get("type") or row.get("transaction_type")),
                transaction_date=parse_iso_date(row.get("transaction_date") or row.get("date")),
                amount_min=amin,
                amount_max=amax,
                amount_range_raw=amount_raw,
                description_raw=row.get("comment") or row.get("description"),
                source_row_index=i,
                timestamps=ObservationTimestamps(first_seen_at=first_seen_at, ingested_at=first_seen_at),
                warnings=warnings,
            )
        )
    return txs
