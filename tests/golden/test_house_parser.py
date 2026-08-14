from __future__ import annotations

import io
from pathlib import Path
from zipfile import ZipFile

from plutus.domain.enums import ParseStatus, SourceKind, TransactionType
from plutus.providers.disclosures.house.provider import (
    HouseDisclosureProvider,
    parse_index_zip,
)
from plutus.providers.disclosures.protocol import RawFiling, RawFilingRef
from plutus.providers.object_store.store import LocalFilesystemObjectStore

GOLDEN = Path("tests/golden/house")


def _text_filing(name: str) -> RawFiling:
    payload = (GOLDEN / name).read_bytes()
    return RawFiling(
        ref=RawFilingRef(source=SourceKind.HOUSE_CLERK, filing_id=name, doc_id=name, filing_year=2026),
        payload=payload,
        content_type="text/plain",
    )


def test_clean_ptr_golden(tmp_path: Path) -> None:
    store = LocalFilesystemObjectStore(tmp_path)
    parsed = HouseDisclosureProvider(store).parse_filing(_text_filing("clean_ptr.txt"))
    assert parsed.parse_status in {ParseStatus.PARSED, ParseStatus.PARTIAL}
    assert parsed.raw_document and parsed.raw_document.sha256
    tickers = {t.disclosed_ticker for t in parsed.transactions}
    assert "NVDA" in tickers
    assert "AAPL" in tickers
    missing = [t for t in parsed.transactions if t.disclosed_ticker is None]
    assert missing  # do not drop unresolved
    assert any("missing_ticker" in t.warnings for t in missing)
    nvda = next(t for t in parsed.transactions if t.disclosed_ticker == "NVDA")
    assert nvda.transaction_type == TransactionType.PURCHASE
    assert nvda.amount_min == 15001
    assert parsed.raw_document.object_key.endswith(".bin")


def test_multipage_and_amendment() -> None:
    p = HouseDisclosureProvider()
    multi = p.parse_filing(_text_filing("multipage_ptr.txt"))
    assert len(multi.transactions) == 2
    amd = p.parse_filing(_text_filing("amendment_ptr.txt"))
    assert amd.transactions[0].amount_min == 100001


def test_idempotent_archive(tmp_path: Path) -> None:
    store = LocalFilesystemObjectStore(tmp_path)
    p = HouseDisclosureProvider(store)
    a = p.parse_filing(_text_filing("clean_ptr.txt"))
    b = p.parse_filing(_text_filing("clean_ptr.txt"))
    assert a.raw_document.sha256 == b.raw_document.sha256


def test_index_zip_filters_ptr() -> None:
    buf = io.BytesIO()
    with ZipFile(buf, "w") as zf:
        zf.writestr("index.xml", (GOLDEN / "index.xml").read_text())
    refs = parse_index_zip(buf.getvalue())
    assert len(refs) == 1
    assert refs[0].doc_id == "20001234"
    assert refs[0].filing_type == "PTR"
