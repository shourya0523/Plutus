from __future__ import annotations

from pathlib import Path

from plutus.domain.enums import ParseStatus, SourceKind
from plutus.providers.disclosures.protocol import RawFiling, RawFilingRef
from plutus.providers.disclosures.senate.provider import SenateDisclosureProvider
from plutus.providers.object_store.store import LocalFilesystemObjectStore


def test_senate_html_golden(tmp_path: Path) -> None:
    html = Path("tests/golden/senate/clean.html").read_bytes()
    raw = RawFiling(
        ref=RawFilingRef(source=SourceKind.SENATE_EFD, filing_id="S-1", doc_id="S-1"),
        payload=html,
        content_type="text/html",
    )
    parsed = SenateDisclosureProvider(LocalFilesystemObjectStore(tmp_path)).parse_filing(raw)
    assert parsed.parse_status == ParseStatus.PARSED
    assert parsed.raw_document.sha256
    assert parsed.transactions[0].disclosed_ticker == "MSFT"
    assert parsed.transactions[1].disclosed_ticker is None
    assert "missing_ticker" in parsed.transactions[1].warnings
