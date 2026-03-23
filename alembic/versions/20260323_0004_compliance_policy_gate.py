"""add compliance pipeline tables

Revision ID: 20260323_0004
Revises: 20260319_0003
Create Date: 2026-03-23 00:00:00
"""

from alembic import op
import sqlalchemy as sa


revision = "20260323_0004"
down_revision = "20260319_0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "compliance_runs",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("generation_run_id", sa.String(length=36), nullable=False),
        sa.Column("scoring_run_id", sa.String(length=36), nullable=False),
        sa.Column("ingest_run_id", sa.String(length=36), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("policy_version", sa.String(length=64), nullable=False),
        sa.Column("check_version", sa.String(length=64), nullable=False),
        sa.Column("idempotency_key", sa.String(length=128), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["generation_run_id"], ["generation_runs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["ingest_run_id"], ["ingest_runs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["scoring_run_id"], ["scoring_runs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("idempotency_key"),
    )
    op.create_index("ix_compliance_runs_generation_run_id", "compliance_runs", ["generation_run_id"])
    op.create_index("ix_compliance_runs_ingest_run_id", "compliance_runs", ["ingest_run_id"])
    op.create_index("ix_compliance_runs_scoring_run_id", "compliance_runs", ["scoring_run_id"])

    op.create_table(
        "compliance_decisions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("compliance_run_id", sa.String(length=36), nullable=False),
        sa.Column("draft_pack_id", sa.String(length=36), nullable=False),
        sa.Column("generation_run_id", sa.String(length=36), nullable=False),
        sa.Column("ranked_topic_id", sa.String(length=36), nullable=False),
        sa.Column("scoring_run_id", sa.String(length=36), nullable=False),
        sa.Column("ingest_run_id", sa.String(length=36), nullable=False),
        sa.Column("topic_id", sa.String(length=128), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("flags", sa.JSON(), nullable=False),
        sa.Column("required_disclosures", sa.JSON(), nullable=False),
        sa.Column("required_labels", sa.JSON(), nullable=False),
        sa.Column("rationale", sa.JSON(), nullable=False),
        sa.Column("asset_plan", sa.JSON(), nullable=False),
        sa.Column("policy_version", sa.String(length=64), nullable=False),
        sa.Column("check_version", sa.String(length=64), nullable=False),
        sa.Column("idempotency_key", sa.String(length=128), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["compliance_run_id"], ["compliance_runs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["draft_pack_id"], ["draft_packs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["generation_run_id"], ["generation_runs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["ingest_run_id"], ["ingest_runs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["ranked_topic_id"], ["ranked_topics.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["scoring_run_id"], ["scoring_runs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("idempotency_key"),
    )
    op.create_index("ix_compliance_decisions_compliance_run_id", "compliance_decisions", ["compliance_run_id"])
    op.create_index("ix_compliance_decisions_draft_pack_id", "compliance_decisions", ["draft_pack_id"])
    op.create_index("ix_compliance_decisions_generation_run_id", "compliance_decisions", ["generation_run_id"])
    op.create_index("ix_compliance_decisions_ingest_run_id", "compliance_decisions", ["ingest_run_id"])
    op.create_index("ix_compliance_decisions_ranked_topic_id", "compliance_decisions", ["ranked_topic_id"])
    op.create_index("ix_compliance_decisions_scoring_run_id", "compliance_decisions", ["scoring_run_id"])
    op.create_index("ix_compliance_decisions_topic_id", "compliance_decisions", ["topic_id"])


def downgrade() -> None:
    op.drop_index("ix_compliance_decisions_topic_id", table_name="compliance_decisions")
    op.drop_index("ix_compliance_decisions_scoring_run_id", table_name="compliance_decisions")
    op.drop_index("ix_compliance_decisions_ranked_topic_id", table_name="compliance_decisions")
    op.drop_index("ix_compliance_decisions_ingest_run_id", table_name="compliance_decisions")
    op.drop_index("ix_compliance_decisions_generation_run_id", table_name="compliance_decisions")
    op.drop_index("ix_compliance_decisions_draft_pack_id", table_name="compliance_decisions")
    op.drop_index("ix_compliance_decisions_compliance_run_id", table_name="compliance_decisions")
    op.drop_table("compliance_decisions")

    op.drop_index("ix_compliance_runs_scoring_run_id", table_name="compliance_runs")
    op.drop_index("ix_compliance_runs_ingest_run_id", table_name="compliance_runs")
    op.drop_index("ix_compliance_runs_generation_run_id", table_name="compliance_runs")
    op.drop_table("compliance_runs")
