from __future__ import annotations

from datetime import datetime
from typing import Protocol, runtime_checkable

from plutus.domain.models import DisclosureTransaction


@runtime_checkable
class KnowledgeView(Protocol):
    def at(self, as_of: datetime) -> KnowledgeView: ...

    def disclosures(self) -> list[DisclosureTransaction]: ...

    def contains_filing(self, filing_id: str) -> bool: ...


class InMemoryKnowledgeView:
    def __init__(self, rows: list[DisclosureTransaction] | None = None, *, as_of: datetime | None = None) -> None:
        self._rows = rows or []
        self._as_of = as_of

    def at(self, as_of: datetime) -> InMemoryKnowledgeView:
        visible = []
        for r in self._rows:
            kt = _knowledge_time(r)
            if kt is not None and kt <= as_of:
                visible.append(r)
        return InMemoryKnowledgeView(visible, as_of=as_of)

    def disclosures(self) -> list[DisclosureTransaction]:
        return list(self._rows)

    def contains_filing(self, filing_id: str) -> bool:
        return any(r.filing_id == filing_id for r in self._rows)


def _knowledge_time(row: DisclosureTransaction) -> datetime | None:
    ts = row.timestamps
    return ts.first_seen_at or ts.published_at or None
