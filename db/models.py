from __future__ import annotations

from datetime import datetime, timezone
from enum import StrEnum
from uuid import uuid4

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from db.base import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ContentLifecycleState(StrEnum):
    INGESTED = "INGESTED"
    SCORED = "SCORED"
    DRAFTED = "DRAFTED"
    ASSEMBLED = "ASSEMBLED"
    REVIEWED = "REVIEWED"
    PUBLISHED = "PUBLISHED"
    EXPORTED = "EXPORTED"


class IngestRunStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class ScoringRunStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class GenerationRunStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class ComplianceRunStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class ReviewDecisionStatus(StrEnum):
    APPROVED = "approved"
    REJECTED = "rejected"
    HOLD = "hold"


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utcnow,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utcnow,
        onupdate=utcnow,
    )


class AuditEvent(TimestampMixin, Base):
    __tablename__ = "audit_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    actor_type: Mapped[str] = mapped_column(String(32))
    actor_id: Mapped[str] = mapped_column(String(128))
    action: Mapped[str] = mapped_column(String(128))
    subject_id: Mapped[str] = mapped_column(String(128))
    metadata_json: Mapped[dict] = mapped_column(JSON, default=dict)


class IngestRun(TimestampMixin, Base):
    __tablename__ = "ingest_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    source: Mapped[str] = mapped_column(String(64))
    geo: Mapped[str] = mapped_column(String(16))
    hours: Mapped[int] = mapped_column(Integer)
    category_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(32))
    idempotency_key: Mapped[str] = mapped_column(String(128), unique=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    topic_signals: Mapped[list["TopicSignal"]] = relationship(
        back_populates="ingest_run",
        cascade="all, delete-orphan",
    )
    scoring_runs: Mapped[list["ScoringRun"]] = relationship(
        back_populates="ingest_run",
        cascade="all, delete-orphan",
    )


class TopicSignal(TimestampMixin, Base):
    __tablename__ = "topic_signals"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    ingest_run_id: Mapped[str] = mapped_column(
        ForeignKey("ingest_runs.id", ondelete="CASCADE"),
        index=True,
    )
    topic_id: Mapped[str] = mapped_column(String(128), index=True)
    title: Mapped[str] = mapped_column(String(512))
    geo: Mapped[str] = mapped_column(String(16))
    hours_window: Mapped[int] = mapped_column(Integer)
    captured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    provider: Mapped[str] = mapped_column(String(64))
    provider_signal: Mapped[dict] = mapped_column(JSON, default=dict)
    source_payload_ref: Mapped[str] = mapped_column(String(512))

    ingest_run: Mapped[IngestRun] = relationship(back_populates="topic_signals")
    ranked_topics: Mapped[list["RankedTopic"]] = relationship(back_populates="topic_signal")


class ScoringRun(TimestampMixin, Base):
    __tablename__ = "scoring_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    ingest_run_id: Mapped[str] = mapped_column(
        ForeignKey("ingest_runs.id", ondelete="CASCADE"),
        index=True,
    )
    status: Mapped[str] = mapped_column(String(32))
    scoring_version: Mapped[str] = mapped_column(String(64))
    idempotency_key: Mapped[str] = mapped_column(String(128), unique=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    ingest_run: Mapped[IngestRun] = relationship(back_populates="scoring_runs")
    ranked_topics: Mapped[list["RankedTopic"]] = relationship(
        back_populates="scoring_run",
        cascade="all, delete-orphan",
    )
    generation_runs: Mapped[list["GenerationRun"]] = relationship(
        back_populates="scoring_run",
        cascade="all, delete-orphan",
    )


class RankedTopic(TimestampMixin, Base):
    __tablename__ = "ranked_topics"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    scoring_run_id: Mapped[str] = mapped_column(
        ForeignKey("scoring_runs.id", ondelete="CASCADE"),
        index=True,
    )
    topic_signal_id: Mapped[str] = mapped_column(
        ForeignKey("topic_signals.id", ondelete="CASCADE"),
        index=True,
    )
    topic_id: Mapped[str] = mapped_column(String(128), index=True)
    score: Mapped[float] = mapped_column(Float)
    score_breakdown: Mapped[dict] = mapped_column(JSON, default=dict)
    novelty_cluster_id: Mapped[str] = mapped_column(String(128))
    risk_level: Mapped[str] = mapped_column(String(16))
    feasibility: Mapped[str] = mapped_column(String(16))
    selected_for_generation: Mapped[bool] = mapped_column(Boolean)

    scoring_run: Mapped[ScoringRun] = relationship(back_populates="ranked_topics")
    topic_signal: Mapped[TopicSignal] = relationship(back_populates="ranked_topics")
    draft_packs: Mapped[list["DraftPackRecord"]] = relationship(back_populates="ranked_topic")


class GenerationRun(TimestampMixin, Base):
    __tablename__ = "generation_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    scoring_run_id: Mapped[str] = mapped_column(
        ForeignKey("scoring_runs.id", ondelete="CASCADE"),
        index=True,
    )
    status: Mapped[str] = mapped_column(String(32))
    generation_format: Mapped[str] = mapped_column(String(16))
    platform_target: Mapped[str] = mapped_column(String(64))
    tone: Mapped[str] = mapped_column(String(64))
    language: Mapped[str] = mapped_column(String(16))
    prompt_version: Mapped[str] = mapped_column(String(64))
    provider_name: Mapped[str] = mapped_column(String(64))
    model_version: Mapped[str] = mapped_column(String(64))
    idempotency_key: Mapped[str] = mapped_column(String(128), unique=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    scoring_run: Mapped[ScoringRun] = relationship(back_populates="generation_runs")
    draft_packs: Mapped[list["DraftPackRecord"]] = relationship(
        back_populates="generation_run",
        cascade="all, delete-orphan",
    )
    compliance_runs: Mapped[list["ComplianceRun"]] = relationship(
        back_populates="generation_run",
        cascade="all, delete-orphan",
    )


class DraftPackRecord(TimestampMixin, Base):
    __tablename__ = "draft_packs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    generation_run_id: Mapped[str] = mapped_column(
        ForeignKey("generation_runs.id", ondelete="CASCADE"),
        index=True,
    )
    ranked_topic_id: Mapped[str] = mapped_column(
        ForeignKey("ranked_topics.id", ondelete="CASCADE"),
        index=True,
    )
    scoring_run_id: Mapped[str] = mapped_column(
        ForeignKey("scoring_runs.id", ondelete="CASCADE"),
        index=True,
    )
    ingest_run_id: Mapped[str] = mapped_column(
        ForeignKey("ingest_runs.id", ondelete="CASCADE"),
        index=True,
    )
    topic_id: Mapped[str] = mapped_column(String(128), index=True)
    lifecycle_state: Mapped[str] = mapped_column(String(32))
    generation_format: Mapped[str] = mapped_column(String(16))
    platform_target: Mapped[str] = mapped_column(String(64))
    tone: Mapped[str] = mapped_column(String(64))
    language: Mapped[str] = mapped_column(String(16))
    hook: Mapped[str] = mapped_column(Text)
    outline: Mapped[list[str]] = mapped_column(JSON, default=list)
    script: Mapped[str] = mapped_column(Text)
    titles: Mapped[list[str]] = mapped_column(JSON, default=list)
    captions: Mapped[list[str]] = mapped_column(JSON, default=list)
    tags: Mapped[list[str]] = mapped_column(JSON, default=list)
    cta: Mapped[str] = mapped_column(Text)
    compliance_hints: Mapped[dict] = mapped_column(JSON, default=dict)
    prompt_version: Mapped[str] = mapped_column(String(64))
    provider_name: Mapped[str] = mapped_column(String(64))
    model_version: Mapped[str] = mapped_column(String(64))
    idempotency_key: Mapped[str] = mapped_column(String(128), unique=True)

    generation_run: Mapped[GenerationRun] = relationship(back_populates="draft_packs")
    ranked_topic: Mapped[RankedTopic] = relationship(back_populates="draft_packs")
    compliance_decisions: Mapped[list["ComplianceDecisionRecord"]] = relationship(
        back_populates="draft_pack",
        cascade="all, delete-orphan",
    )
    review_decisions: Mapped[list["ReviewDecisionRecord"]] = relationship(
        back_populates="draft_pack",
        cascade="all, delete-orphan",
    )


class ComplianceRun(TimestampMixin, Base):
    __tablename__ = "compliance_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    generation_run_id: Mapped[str] = mapped_column(
        ForeignKey("generation_runs.id", ondelete="CASCADE"),
        index=True,
    )
    scoring_run_id: Mapped[str] = mapped_column(
        ForeignKey("scoring_runs.id", ondelete="CASCADE"),
        index=True,
    )
    ingest_run_id: Mapped[str] = mapped_column(
        ForeignKey("ingest_runs.id", ondelete="CASCADE"),
        index=True,
    )
    status: Mapped[str] = mapped_column(String(32))
    policy_version: Mapped[str] = mapped_column(String(64))
    check_version: Mapped[str] = mapped_column(String(64))
    idempotency_key: Mapped[str] = mapped_column(String(128), unique=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    generation_run: Mapped[GenerationRun] = relationship(back_populates="compliance_runs")
    decisions: Mapped[list["ComplianceDecisionRecord"]] = relationship(
        back_populates="compliance_run",
        cascade="all, delete-orphan",
    )


class ComplianceDecisionRecord(TimestampMixin, Base):
    __tablename__ = "compliance_decisions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    compliance_run_id: Mapped[str] = mapped_column(
        ForeignKey("compliance_runs.id", ondelete="CASCADE"),
        index=True,
    )
    draft_pack_id: Mapped[str] = mapped_column(
        ForeignKey("draft_packs.id", ondelete="CASCADE"),
        index=True,
    )
    generation_run_id: Mapped[str] = mapped_column(
        ForeignKey("generation_runs.id", ondelete="CASCADE"),
        index=True,
    )
    ranked_topic_id: Mapped[str] = mapped_column(
        ForeignKey("ranked_topics.id", ondelete="CASCADE"),
        index=True,
    )
    scoring_run_id: Mapped[str] = mapped_column(
        ForeignKey("scoring_runs.id", ondelete="CASCADE"),
        index=True,
    )
    ingest_run_id: Mapped[str] = mapped_column(
        ForeignKey("ingest_runs.id", ondelete="CASCADE"),
        index=True,
    )
    topic_id: Mapped[str] = mapped_column(String(128), index=True)
    status: Mapped[str] = mapped_column(String(32))
    flags: Mapped[list[str]] = mapped_column(JSON, default=list)
    required_disclosures: Mapped[list[str]] = mapped_column(JSON, default=list)
    required_labels: Mapped[list[str]] = mapped_column(JSON, default=list)
    rationale: Mapped[dict] = mapped_column(JSON, default=dict)
    asset_plan: Mapped[dict] = mapped_column(JSON, default=dict)
    policy_version: Mapped[str] = mapped_column(String(64))
    check_version: Mapped[str] = mapped_column(String(64))
    idempotency_key: Mapped[str] = mapped_column(String(128), unique=True)

    compliance_run: Mapped[ComplianceRun] = relationship(back_populates="decisions")
    draft_pack: Mapped[DraftPackRecord] = relationship(back_populates="compliance_decisions")
    review_decisions: Mapped[list["ReviewDecisionRecord"]] = relationship(
        back_populates="compliance_decision",
        cascade="all, delete-orphan",
    )


class ReviewDecisionRecord(TimestampMixin, Base):
    __tablename__ = "review_decisions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    compliance_run_id: Mapped[str] = mapped_column(
        ForeignKey("compliance_runs.id", ondelete="CASCADE"),
        index=True,
    )
    compliance_decision_id: Mapped[str] = mapped_column(
        ForeignKey("compliance_decisions.id", ondelete="CASCADE"),
        index=True,
    )
    draft_pack_id: Mapped[str] = mapped_column(
        ForeignKey("draft_packs.id", ondelete="CASCADE"),
        index=True,
    )
    generation_run_id: Mapped[str] = mapped_column(
        ForeignKey("generation_runs.id", ondelete="CASCADE"),
        index=True,
    )
    ranked_topic_id: Mapped[str] = mapped_column(
        ForeignKey("ranked_topics.id", ondelete="CASCADE"),
        index=True,
    )
    scoring_run_id: Mapped[str] = mapped_column(
        ForeignKey("scoring_runs.id", ondelete="CASCADE"),
        index=True,
    )
    ingest_run_id: Mapped[str] = mapped_column(
        ForeignKey("ingest_runs.id", ondelete="CASCADE"),
        index=True,
    )
    topic_id: Mapped[str] = mapped_column(String(128), index=True)
    reviewer_id: Mapped[str] = mapped_column(String(128))
    status: Mapped[str] = mapped_column(String(32))
    editor_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    edited_fields: Mapped[dict] = mapped_column(JSON, default=dict)
    render_bundle_ref: Mapped[str | None] = mapped_column(String(512), nullable=True)
    reviewed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    idempotency_key: Mapped[str] = mapped_column(String(128), unique=True)

    compliance_decision: Mapped[ComplianceDecisionRecord] = relationship(
        back_populates="review_decisions"
    )
    draft_pack: Mapped[DraftPackRecord] = relationship(back_populates="review_decisions")
