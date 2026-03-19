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
