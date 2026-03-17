from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256

from sqlalchemy import delete, select, text
from sqlalchemy.orm import Session

from db.models import AuditEvent, IngestRun, IngestRunStatus, TopicSignal
from schemas.ingest import TopicSignal as TopicSignalSchema


class Repository:
    def __init__(self, session: Session):
        self.session = session

    def health(self) -> dict[str, str]:
        self.session.execute(text("SELECT 1"))
        return {"status": "ok"}

    def get_or_create_ingest_run(
        self,
        *,
        source: str,
        geo: str,
        hours: int,
        category_id: int | None,
    ) -> tuple[IngestRun, bool]:
        date_bucket = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        idempotency_key = sha256(
            f"{source}:{geo}:{hours}:{category_id}:{date_bucket}".encode("utf-8")
        ).hexdigest()

        existing = self.session.scalar(
            select(IngestRun).where(IngestRun.idempotency_key == idempotency_key)
        )
        if existing is not None:
            return existing, False

        ingest_run = IngestRun(
            source=source,
            geo=geo,
            hours=hours,
            category_id=category_id,
            status=IngestRunStatus.QUEUED.value,
            idempotency_key=idempotency_key,
        )
        self.session.add(ingest_run)
        self.session.commit()
        self.session.refresh(ingest_run)
        return ingest_run, True

    def get_ingest_run(self, ingest_run_id: str) -> IngestRun | None:
        return self.session.get(IngestRun, ingest_run_id)

    def set_ingest_run_status(
        self,
        ingest_run_id: str,
        *,
        status: IngestRunStatus,
        error_message: str | None = None,
        finished_at: datetime | None = None,
    ) -> IngestRun:
        ingest_run = self.session.get(IngestRun, ingest_run_id)
        if ingest_run is None:
            raise ValueError(f"Unknown ingest run: {ingest_run_id}")

        ingest_run.status = status.value
        ingest_run.error_message = error_message
        if status == IngestRunStatus.RUNNING:
            ingest_run.started_at = datetime.now(timezone.utc)
            ingest_run.finished_at = None
        elif finished_at is not None:
            ingest_run.finished_at = finished_at

        self.session.add(ingest_run)
        self.session.commit()
        self.session.refresh(ingest_run)
        return ingest_run

    def replace_topic_signals(
        self,
        ingest_run_id: str,
        topic_signals: list[TopicSignalSchema],
    ) -> None:
        self.session.execute(delete(TopicSignal).where(TopicSignal.ingest_run_id == ingest_run_id))
        self.session.add_all(
            [
                TopicSignal(
                    ingest_run_id=ingest_run_id,
                    topic_id=signal.topic_id,
                    title=signal.title,
                    geo=signal.geo,
                    hours_window=signal.hours_window,
                    captured_at=signal.captured_at,
                    provider=signal.provider,
                    provider_signal=signal.provider_signal,
                    source_payload_ref=signal.source_payload_ref,
                )
                for signal in topic_signals
            ]
        )
        self.session.commit()

    def count_topic_signals(self, ingest_run_id: str) -> int:
        ingest_run = self.session.get(IngestRun, ingest_run_id)
        if ingest_run is None:
            raise ValueError(f"Unknown ingest run: {ingest_run_id}")
        return len(ingest_run.topic_signals)

    def create_audit_event(
        self,
        *,
        actor_type: str,
        actor_id: str,
        action: str,
        subject_id: str,
        metadata_json: dict,
    ) -> AuditEvent:
        event = AuditEvent(
            actor_type=actor_type,
            actor_id=actor_id,
            action=action,
            subject_id=subject_id,
            metadata_json=metadata_json,
        )
        self.session.add(event)
        self.session.commit()
        self.session.refresh(event)
        return event

    def list_audit_events(self, subject_id: str | None = None) -> list[AuditEvent]:
        statement = select(AuditEvent).order_by(AuditEvent.created_at.asc())
        if subject_id is not None:
            statement = statement.where(AuditEvent.subject_id == subject_id)
        return list(self.session.scalars(statement))

    def list_ingest_runs(self, limit: int = 20) -> list[IngestRun]:
        statement = select(IngestRun).order_by(IngestRun.created_at.desc()).limit(limit)
        return list(self.session.scalars(statement))
