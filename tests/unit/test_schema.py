from __future__ import annotations

from plutus.domain.persistence import Base, make_engine


def test_schema_creates() -> None:
    engine = make_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    names = set(Base.metadata.tables)
    for required in ("strategy_runs", "experiments", "order_intents", "raw_documents", "jobs"):
        assert required in names
