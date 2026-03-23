"""add generation pipeline tables

Revision ID: 20260319_0003
Revises: 20260318_0002
Create Date: 2026-03-19 00:00:00
"""

from alembic import op
import sqlalchemy as sa


revision = "20260319_0003"
down_revision = "20260318_0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "generation_runs",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("scoring_run_id", sa.String(length=36), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("generation_format", sa.String(length=16), nullable=False),
        sa.Column("platform_target", sa.String(length=64), nullable=False),
        sa.Column("tone", sa.String(length=64), nullable=False),
        sa.Column("language", sa.String(length=16), nullable=False),
        sa.Column("prompt_version", sa.String(length=64), nullable=False),
        sa.Column("provider_name", sa.String(length=64), nullable=False),
        sa.Column("model_version", sa.String(length=64), nullable=False),
        sa.Column("idempotency_key", sa.String(length=128), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["scoring_run_id"], ["scoring_runs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("idempotency_key"),
    )
    op.create_index("ix_generation_runs_scoring_run_id", "generation_runs", ["scoring_run_id"])

    op.create_table(
        "draft_packs",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("generation_run_id", sa.String(length=36), nullable=False),
        sa.Column("ranked_topic_id", sa.String(length=36), nullable=False),
        sa.Column("scoring_run_id", sa.String(length=36), nullable=False),
        sa.Column("ingest_run_id", sa.String(length=36), nullable=False),
        sa.Column("topic_id", sa.String(length=128), nullable=False),
        sa.Column("lifecycle_state", sa.String(length=32), nullable=False),
        sa.Column("generation_format", sa.String(length=16), nullable=False),
        sa.Column("platform_target", sa.String(length=64), nullable=False),
        sa.Column("tone", sa.String(length=64), nullable=False),
        sa.Column("language", sa.String(length=16), nullable=False),
        sa.Column("hook", sa.Text(), nullable=False),
        sa.Column("outline", sa.JSON(), nullable=False),
        sa.Column("script", sa.Text(), nullable=False),
        sa.Column("titles", sa.JSON(), nullable=False),
        sa.Column("captions", sa.JSON(), nullable=False),
        sa.Column("tags", sa.JSON(), nullable=False),
        sa.Column("cta", sa.Text(), nullable=False),
        sa.Column("compliance_hints", sa.JSON(), nullable=False),
        sa.Column("prompt_version", sa.String(length=64), nullable=False),
        sa.Column("provider_name", sa.String(length=64), nullable=False),
        sa.Column("model_version", sa.String(length=64), nullable=False),
        sa.Column("idempotency_key", sa.String(length=128), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["generation_run_id"], ["generation_runs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["ranked_topic_id"], ["ranked_topics.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["scoring_run_id"], ["scoring_runs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["ingest_run_id"], ["ingest_runs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("idempotency_key"),
    )
    op.create_index("ix_draft_packs_generation_run_id", "draft_packs", ["generation_run_id"])
    op.create_index("ix_draft_packs_ranked_topic_id", "draft_packs", ["ranked_topic_id"])
    op.create_index("ix_draft_packs_scoring_run_id", "draft_packs", ["scoring_run_id"])
    op.create_index("ix_draft_packs_ingest_run_id", "draft_packs", ["ingest_run_id"])
    op.create_index("ix_draft_packs_topic_id", "draft_packs", ["topic_id"])


def downgrade() -> None:
    op.drop_index("ix_draft_packs_topic_id", table_name="draft_packs")
    op.drop_index("ix_draft_packs_ingest_run_id", table_name="draft_packs")
    op.drop_index("ix_draft_packs_scoring_run_id", table_name="draft_packs")
    op.drop_index("ix_draft_packs_ranked_topic_id", table_name="draft_packs")
    op.drop_index("ix_draft_packs_generation_run_id", table_name="draft_packs")
    op.drop_table("draft_packs")
    op.drop_index("ix_generation_runs_scoring_run_id", table_name="generation_runs")
    op.drop_table("generation_runs")
