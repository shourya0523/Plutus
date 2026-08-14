from __future__ import annotations

import io
import re
from datetime import datetime
from zipfile import ZipFile

from plutus.domain.enums import OwnerType, ParseStatus, SourceKind, TransactionType
from plutus.domain.models import DisclosureTransaction, ObservationTimestamps, RawDocument
from plutus.providers.disclosures.protocol import ParsedDisclosure, RawFiling, RawFilingRef
from plutus.providers.object_store.store import ObjectStore

PARSER_VERSION = "house-ptr-v1"

OWNER_MAP = {
    "self": OwnerType.SELF,
    "spouse": OwnerType.SPOUSE,
    "dependent child": OwnerType.DEPENDENT_CHILD,
    "joint": OwnerType.JOINT,
}

TX_MAP = {
    "p": TransactionType.PURCHASE,
    "purchase": TransactionType.PURCHASE,
    "s": TransactionType.SALE,
    "sale": TransactionType.SALE,
    "e": TransactionType.EXCHANGE,
    "exchange": TransactionType.EXCHANGE,
}

AMOUNT_RE = re.compile(
    r"\$?\s*([\d,]+)\s*(?:-|–|to)\s*\$?\s*([\d,]+)|"
    r"\$?\s*([\d,]+)\s*\+|over\s*\$?\s*([\d,]+)",
    re.I,
)


def parse_amount_range(raw: str | None) -> tuple[float | None, float | None]:
    if not raw:
        return None, None
    m = AMOUNT_RE.search(raw.replace(",", ""))
    if not m:
        digits = re.findall(r"\d+", raw.replace(",", ""))
        if digits:
            return float(digits[0]), float(digits[-1]) if len(digits) > 1 else None
        return None, None
    if m.group(1) and m.group(2):
        return float(m.group(1)), float(m.group(2))
    hi = m.group(3) or m.group(4)
    return float(hi) if hi else None, None


def _owner(raw: str | None) -> OwnerType:
    if not raw:
        return OwnerType.UNKNOWN
    return OWNER_MAP.get(raw.strip().lower(), OwnerType.UNKNOWN)


def _tx(raw: str | None) -> TransactionType:
    if not raw:
        return TransactionType.OTHER
    return TX_MAP.get(raw.strip().lower(), TransactionType.OTHER)


def parse_iso_date(raw: str | None) -> datetime | None:
    if not raw:
        return None
    raw = raw.strip()
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%m/%d/%y"):
        try:
            return datetime.strptime(raw, fmt)
        except ValueError:
            continue
    return None


def parse_ptr_rows(
    rows: list[dict[str, str]],
    *,
    filing_id: str,
    document_id: str,
    first_seen_at: datetime | None = None,
    published_at: datetime | None = None,
) -> list[DisclosureTransaction]:
    out: list[DisclosureTransaction] = []
    for i, row in enumerate(rows):
        asset = row.get("asset") or row.get("asset_raw") or row.get("description") or ""
        ticker = row.get("ticker") or row.get("disclosed_ticker") or None
        if ticker == "":
            ticker = None
        amount_raw = row.get("amount") or row.get("amount_range_raw")
        amin, amax = parse_amount_range(amount_raw)
        warnings: list[str] = []
        if not asset:
            warnings.append("missing_asset")
        if ticker is None:
            warnings.append("missing_ticker")
        tx_date = parse_iso_date(row.get("transaction_date") or row.get("date"))
        notif = parse_iso_date(row.get("notification_date"))
        out.append(
            DisclosureTransaction(
                source_kind=SourceKind.HOUSE_CLERK,
                filing_id=filing_id,
                document_id=document_id,
                owner=_owner(row.get("owner")),
                asset_raw=asset,
                disclosed_ticker=ticker,
                asset_type_raw=row.get("asset_type") or row.get("asset_type_raw"),
                transaction_type=_tx(row.get("transaction_type") or row.get("type")),
                transaction_date=tx_date,
                notification_date=notif,
                amount_min=amin,
                amount_max=amax,
                amount_range_raw=amount_raw,
                capital_gains_gt_200=(
                    row.get("capital_gains_gt_200", "").lower() in {"true", "yes", "1"}
                    if row.get("capital_gains_gt_200")
                    else None
                ),
                description_raw=row.get("description") or row.get("description_raw"),
                source_row_index=i,
                timestamps=ObservationTimestamps(
                    effective_at=tx_date,
                    published_at=published_at,
                    first_seen_at=first_seen_at,
                    ingested_at=first_seen_at,
                ),
                warnings=warnings,
            )
        )
    return out


def parse_index_zip(data: bytes) -> list[RawFilingRef]:
    """Parse House year-index ZIP containing FD XML/index entries."""
    refs: list[RawFilingRef] = []
    with ZipFile(io.BytesIO(data)) as zf:
        for name in zf.namelist():
            payload = zf.read(name).decode("utf-8", errors="replace")
            if name.lower().endswith((".xml", ".txt", ".csv")):
                refs.extend(_refs_from_index_text(payload))
    return refs


def _refs_from_index_text(text: str) -> list[RawFilingRef]:
    refs: list[RawFilingRef] = []
    # XML-ish: <Filing DocID="..." FilingType="P" Year="2026" FilingDate="...">
    for m in re.finditer(
        r'DocID="(?P<doc>[^"]+)".*?FilingType="(?P<ft>[^"]+)".*?Year="(?P<year>\d+)"(?:.*?FilingDate="(?P<fd>[^"]+)")?',
        text,
        re.I | re.S,
    ):
        if m.group("ft").upper() not in {"P", "PTR", "PERIODIC TRANSACTION REPORT"}:
            continue
        year = int(m.group("year"))
        refs.append(
            RawFilingRef(
                source=SourceKind.HOUSE_CLERK,
                filing_id=m.group("doc"),
                doc_id=m.group("doc"),
                filing_year=year,
                filing_type="PTR",
                raw_url=f"https://disclosures-clerk.house.gov/public_disc/ptr-pdfs/{year}/{m.group('doc')}.pdf",
            )
        )
    # CSV fallback: doc_id,filing_type,year
    if not refs:
        for line in text.splitlines():
            parts = [p.strip() for p in line.split(",")]
            if len(parts) >= 3 and parts[1].upper() in {"P", "PTR"}:
                refs.append(
                    RawFilingRef(
                        source=SourceKind.HOUSE_CLERK,
                        filing_id=parts[0],
                        doc_id=parts[0],
                        filing_year=int(parts[2]),
                        filing_type="PTR",
                    )
                )
    return refs


class HouseDisclosureProvider:
    def __init__(self, store: ObjectStore | None = None) -> None:
        self.store = store

    def discover_filings(self, since: datetime) -> list[RawFilingRef]:
        return []

    def fetch_filing(self, ref: RawFilingRef) -> RawFiling:
        raise NotImplementedError("live House fetch is @network only")

    def parse_filing(self, raw: RawFiling) -> ParsedDisclosure:
        text = raw.payload.decode("utf-8", errors="replace") if raw.content_type.startswith("text") else ""
        if not text:
            try:
                import pdfplumber

                with pdfplumber.open(io.BytesIO(raw.payload)) as pdf:
                    text = "\n".join(page.extract_text() or "" for page in pdf.pages)
            except Exception:
                return ParsedDisclosure(
                    filing=raw.ref,
                    parse_status=ParseStatus.FAILED,
                    parser_version=PARSER_VERSION,
                    warnings=["pdf_extract_failed"],
                )
        rows = _rows_from_ptr_text(text)
        status = ParseStatus.PARSED if rows else ParseStatus.PARTIAL
        if not rows:
            status = ParseStatus.NEEDS_OCR if not text.strip() else ParseStatus.PARTIAL
        txs = parse_ptr_rows(
            rows,
            filing_id=raw.ref.filing_id,
            document_id=raw.ref.doc_id or raw.ref.filing_id,
        )
        sha = raw.sha256
        raw_doc = None
        if self.store and raw.payload:
            key = f"house/{raw.ref.filing_year or 'unknown'}/{raw.ref.filing_id}.bin"
            meta = self.store.put(key, raw.payload, content_type=raw.content_type)
            sha = meta["sha256"]
            raw_doc = RawDocument(
                source_id=raw.ref.filing_id,
                object_key=key,
                sha256=sha,
                content_type=raw.content_type,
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


def _rows_from_ptr_text(text: str) -> list[dict[str, str]]:
    """Very small PTR text table parser. Pipe or tab separated with header."""
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if not lines:
        return []
    header_idx = 0
    for i, ln in enumerate(lines):
        low = ln.lower()
        if "asset" in low and ("type" in low or "transaction" in low or "amount" in low):
            header_idx = i
            break
    sep = "|" if "|" in lines[header_idx] else "\t" if "\t" in lines[header_idx] else None
    if sep:
        headers = [h.strip().lower().replace(" ", "_") for h in lines[header_idx].split(sep)]
        rows = []
        for ln in lines[header_idx + 1 :]:
            cols = [c.strip() for c in ln.split(sep)]
            if len(cols) != len(headers):
                continue
            rows.append(dict(zip(headers, cols, strict=False)))
        return rows
    return []
