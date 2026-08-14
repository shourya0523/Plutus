"""initial

Revision ID: 0001_initial
Revises:
Create Date: 2026-08-14
"""

from alembic import op
import sqlalchemy as sa

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "strategy_runs",
        sa.Column("run_id", sa.String(40), primary_key=True),
        sa.Column("strategy_id", sa.String(80)),
        sa.Column("strategy_version", sa.String(40)),
        sa.Column("as_of", sa.String(40)),
        sa.Column("payload", sa.JSON()),
    )
    op.create_table(
        "portfolio_snapshots",
        sa.Column("snapshot_id", sa.String(40), primary_key=True),
        sa.Column("as_of", sa.String(40)),
        sa.Column("nav", sa.Float()),
        sa.Column("payload", sa.JSON()),
    )
    op.create_table(
        "order_intents",
        sa.Column("intent_id", sa.String(40), primary_key=True),
        sa.Column("payload", sa.JSON()),
    )
    op.create_table(
        "risk_decisions",
        sa.Column("risk_decision_id", sa.String(40), primary_key=True),
        sa.Column("intent_id", sa.String(40)),
        sa.Column("decision", sa.String(20)),
        sa.Column("payload", sa.JSON()),
    )
    op.create_table(
        "experiments",
        sa.Column("experiment_id", sa.String(40), primary_key=True),
        sa.Column("hypothesis", sa.Text()),
        sa.Column("strategy_id", sa.String(80)),
        sa.Column("strategy_version", sa.String(40)),
        sa.Column("dataset_snapshot", sa.String(200)),
        sa.Column("dataset_quality", sa.String(40)),
        sa.Column("status", sa.String(20)),
        sa.Column("payload", sa.JSON()),
    )
    op.create_table(
        "decision_log",
        sa.Column("entry_id", sa.String(40), primary_key=True),
        sa.Column("payload", sa.JSON()),
    )
    op.create_table(
        "sources",
        sa.Column("source_id", sa.String(40), primary_key=True),
        sa.Column("kind", sa.String(40)),
        sa.Column("uri", sa.Text()),
        sa.Column("payload", sa.JSON()),
    )
    op.create_table(
        "raw_documents",
        sa.Column("document_id", sa.String(40), primary_key=True),
        sa.Column("source_id", sa.String(40)),
        sa.Column("object_key", sa.Text()),
        sa.Column("sha256", sa.String(64)),
        sa.Column("payload", sa.JSON()),
    )
    op.create_table(
        "observations",
        sa.Column("observation_id", sa.String(40), primary_key=True),
        sa.Column("filing_id", sa.String(80), index=True),
        sa.Column("first_seen_at", sa.String(40), nullable=True),
        sa.Column("payload", sa.JSON()),
    )
    op.create_table(
        "theses",
        sa.Column("thesis_id", sa.String(40), primary_key=True),
        sa.Column("payload", sa.JSON()),
    )
    op.create_table(
        "jobs",
        sa.Column("job_id", sa.String(40), primary_key=True),
        sa.Column("job_type", sa.String(80)),
        sa.Column("status", sa.String(20)),
        sa.Column("payload", sa.JSON()),
    )


def downgrade() -> None:
    for t in [
        "jobs", "theses", "observations", "raw_documents", "sources",
        "decision_log", "experiments", "risk_decisions", "order_intents",
        "portfolio_snapshots", "strategy_runs",
    ]:
        op.drop_table(t)
