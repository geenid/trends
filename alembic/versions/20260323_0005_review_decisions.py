"""add review decision table

Revision ID: 20260323_0005
Revises: 20260323_0004
Create Date: 2026-03-23 00:30:00
"""

from alembic import op
import sqlalchemy as sa


revision = "20260323_0005"
down_revision = "20260323_0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "review_decisions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("compliance_run_id", sa.String(length=36), nullable=False),
        sa.Column("compliance_decision_id", sa.String(length=36), nullable=False),
        sa.Column("draft_pack_id", sa.String(length=36), nullable=False),
        sa.Column("generation_run_id", sa.String(length=36), nullable=False),
        sa.Column("ranked_topic_id", sa.String(length=36), nullable=False),
        sa.Column("scoring_run_id", sa.String(length=36), nullable=False),
        sa.Column("ingest_run_id", sa.String(length=36), nullable=False),
        sa.Column("topic_id", sa.String(length=128), nullable=False),
        sa.Column("reviewer_id", sa.String(length=128), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("editor_notes", sa.Text(), nullable=True),
        sa.Column("edited_fields", sa.JSON(), nullable=False),
        sa.Column("render_bundle_ref", sa.String(length=512), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("idempotency_key", sa.String(length=128), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["compliance_decision_id"], ["compliance_decisions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["compliance_run_id"], ["compliance_runs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["draft_pack_id"], ["draft_packs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["generation_run_id"], ["generation_runs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["ingest_run_id"], ["ingest_runs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["ranked_topic_id"], ["ranked_topics.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["scoring_run_id"], ["scoring_runs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("idempotency_key"),
    )
    op.create_index("ix_review_decisions_compliance_run_id", "review_decisions", ["compliance_run_id"])
    op.create_index(
        "ix_review_decisions_compliance_decision_id",
        "review_decisions",
        ["compliance_decision_id"],
    )
    op.create_index("ix_review_decisions_draft_pack_id", "review_decisions", ["draft_pack_id"])
    op.create_index("ix_review_decisions_generation_run_id", "review_decisions", ["generation_run_id"])
    op.create_index("ix_review_decisions_ingest_run_id", "review_decisions", ["ingest_run_id"])
    op.create_index("ix_review_decisions_ranked_topic_id", "review_decisions", ["ranked_topic_id"])
    op.create_index("ix_review_decisions_scoring_run_id", "review_decisions", ["scoring_run_id"])
    op.create_index("ix_review_decisions_topic_id", "review_decisions", ["topic_id"])


def downgrade() -> None:
    op.drop_index("ix_review_decisions_topic_id", table_name="review_decisions")
    op.drop_index("ix_review_decisions_scoring_run_id", table_name="review_decisions")
    op.drop_index("ix_review_decisions_ranked_topic_id", table_name="review_decisions")
    op.drop_index("ix_review_decisions_ingest_run_id", table_name="review_decisions")
    op.drop_index("ix_review_decisions_generation_run_id", table_name="review_decisions")
    op.drop_index("ix_review_decisions_draft_pack_id", table_name="review_decisions")
    op.drop_index("ix_review_decisions_compliance_decision_id", table_name="review_decisions")
    op.drop_index("ix_review_decisions_compliance_run_id", table_name="review_decisions")
    op.drop_table("review_decisions")
