from __future__ import annotations

from datetime import datetime

from plutus.domain.enums import KnowledgeTimeQuality, SourceKind, TransactionType
from plutus.domain.models import DisclosureTransaction, ObservationTimestamps
from plutus.services.knowledge.view import InMemoryKnowledgeView


def _row(filing_id: str, first_seen: str) -> DisclosureTransaction:
    return DisclosureTransaction(
        source_kind=SourceKind.HOUSE_CLERK,
        filing_id=filing_id,
        document_id="doc-1",
        asset_raw="NVIDIA Corporation - Common Stock",
        disclosed_ticker="NVDA",
        transaction_type=TransactionType.PURCHASE,
        timestamps=ObservationTimestamps(
            effective_at=datetime.fromisoformat("2026-06-01T00:00:00+00:00"),
            published_at=datetime.fromisoformat("2026-06-23T00:00:00+00:00"),
            first_seen_at=datetime.fromisoformat(first_seen),
            ingested_at=datetime.fromisoformat(first_seen),
            knowledge_time_quality=KnowledgeTimeQuality.EXACT_FIRST_SEEN,
        ),
    )


def test_knowledge_view_hides_future_filings() -> None:
    filing = _row("PTR-1", "2026-06-23T15:07:00+00:00")
    store = InMemoryKnowledgeView([filing])
    early = store.at(datetime.fromisoformat("2026-06-10T00:00:00+00:00"))
    late = store.at(datetime.fromisoformat("2026-06-24T00:00:00+00:00"))
    assert not early.contains_filing("PTR-1")
    assert late.contains_filing("PTR-1")
