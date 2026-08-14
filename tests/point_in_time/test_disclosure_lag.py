from __future__ import annotations

from datetime import datetime

from plutus.domain.enums import KnowledgeTimeQuality, SourceKind, TransactionType
from plutus.domain.models import DisclosureTransaction, ObservationTimestamps
from plutus.services.knowledge.view import InMemoryKnowledgeView


def test_transaction_date_is_not_knowledge_time() -> None:
    row = DisclosureTransaction(
        source_kind=SourceKind.HOUSE_CLERK,
        filing_id="PTR-lag",
        document_id="d",
        asset_raw="NVDA",
        disclosed_ticker="NVDA",
        transaction_type=TransactionType.PURCHASE,
        timestamps=ObservationTimestamps(
            effective_at=datetime.fromisoformat("2026-06-01T00:00:00+00:00"),
            published_at=datetime.fromisoformat("2026-06-23T00:00:00+00:00"),
            first_seen_at=datetime.fromisoformat("2026-06-23T15:07:00+00:00"),
            knowledge_time_quality=KnowledgeTimeQuality.EXACT_FIRST_SEEN,
        ),
    )
    store = InMemoryKnowledgeView([row])
    assert not store.at(datetime.fromisoformat("2026-06-10T00:00:00+00:00")).contains_filing("PTR-lag")
    assert not store.at(datetime.fromisoformat("2026-06-23T12:00:00+00:00")).contains_filing("PTR-lag")
    assert store.at(datetime.fromisoformat("2026-06-24T00:00:00+00:00")).contains_filing("PTR-lag")
