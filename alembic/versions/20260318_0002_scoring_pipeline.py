"""add scoring pipeline tables

Revision ID: 20260318_0002
Revises: 20260316_0001
Create Date: 2026-03-18 00:00:00
"""

from alembic import op
import sqlalchemy as sa


revision = "20260318_0002"
down_revision = "20260316_0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "scoring_runs",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("ingest_run_id", sa.String(length=36), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("scoring_version", sa.String(length=64), nullable=False),
        sa.Column("idempotency_key", sa.String(length=128), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["ingest_run_id"], ["ingest_runs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("idempotency_key"),
    )
    op.create_index("ix_scoring_runs_ingest_run_id", "scoring_runs", ["ingest_run_id"])

    op.create_table(
        "ranked_topics",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("scoring_run_id", sa.String(length=36), nullable=False),
        sa.Column("topic_signal_id", sa.String(length=36), nullable=False),
        sa.Column("topic_id", sa.String(length=128), nullable=False),
        sa.Column("score", sa.Float(), nullable=False),
        sa.Column("score_breakdown", sa.JSON(), nullable=False),
        sa.Column("novelty_cluster_id", sa.String(length=128), nullable=False),
        sa.Column("risk_level", sa.String(length=16), nullable=False),
        sa.Column("feasibility", sa.String(length=16), nullable=False),
        sa.Column("selected_for_generation", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["scoring_run_id"], ["scoring_runs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["topic_signal_id"], ["topic_signals.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ranked_topics_scoring_run_id", "ranked_topics", ["scoring_run_id"])
    op.create_index("ix_ranked_topics_topic_id", "ranked_topics", ["topic_id"])
    op.create_index("ix_ranked_topics_topic_signal_id", "ranked_topics", ["topic_signal_id"])


def downgrade() -> None:
    op.drop_index("ix_ranked_topics_topic_signal_id", table_name="ranked_topics")
    op.drop_index("ix_ranked_topics_topic_id", table_name="ranked_topics")
    op.drop_index("ix_ranked_topics_scoring_run_id", table_name="ranked_topics")
    op.drop_table("ranked_topics")
    op.drop_index("ix_scoring_runs_ingest_run_id", table_name="scoring_runs")
    op.drop_table("scoring_runs")
