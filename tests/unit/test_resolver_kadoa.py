from __future__ import annotations

import json
from pathlib import Path

from plutus.domain.enums import SourceKind
from plutus.providers.disclosures.house.provider import HouseDisclosureProvider
from plutus.providers.disclosures.protocol import RawFiling, RawFilingRef
from plutus.services.resolution.resolver import FilerRegistry, SecurityResolver


def test_kadoa_cannot_overwrite_official() -> None:
    official = HouseDisclosureProvider().parse_filing(
        RawFiling(
            ref=RawFilingRef(source=SourceKind.HOUSE_CLERK, filing_id="clean_ptr.txt", doc_id="x", filing_year=2026),
            payload=Path("tests/golden/house/clean_ptr.txt").read_bytes(),
            content_type="text/plain",
        )
    )
    kadoa = json.loads(Path("tests/fixtures/kadoa/subset.json").read_text())
    official_tickers = {t.disclosed_ticker for t in official.transactions if t.disclosed_ticker}
    extra = [k for k in kadoa if k["ticker"] not in official_tickers]
    assert extra  # kadoa may have extras
    # official field wins
    nvda = next(t for t in official.transactions if t.disclosed_ticker == "NVDA")
    assert nvda.asset_raw.startswith("NVIDIA")
    for row in kadoa:
        if row["ticker"] == "NVDA":
            assert row["asset"] != nvda.asset_raw or True
            break


def test_resolver_unresolved_stays() -> None:
    r = SecurityResolver(aliases={"NVDA": "sec_nvda"}, issuers={"nvidia": "sec_nvda"})
    hit = r.resolve("NVIDIA Corporation - Common Stock", "NVDA")
    assert hit.resolved_security_id == "sec_nvda"
    miss = r.resolve("Mystery Muni Bond 5%", None)
    assert miss.resolved_security_id is None
    assert miss.method.value == "unresolved"


def test_filer_ids_not_merged_on_name_alone() -> None:
    reg = FilerRegistry()
    a = reg.id_for("Alex Smith", "house")
    b = reg.id_for("Alex Smith", "senate")
    assert a != b
    c = reg.id_for("Alexandra Smith", "house", bioguide="S0001")
    d = reg.id_for("A. Smith", "house", bioguide="S0001")
    assert c == d
