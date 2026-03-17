from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from db.models import AuditEvent, IngestRun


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
    ) -> IngestRun:
        date_bucket = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        idempotency_key = sha256(
            f"{source}:{geo}:{hours}:{category_id}:{date_bucket}".encode("utf-8")
        ).hexdigest()

        existing = self.session.scalar(
            select(IngestRun).where(IngestRun.idempotency_key == idempotency_key)
        )
        if existing is not None:
            return existing

        ingest_run = IngestRun(
            source=source,
            geo=geo,
            hours=hours,
            category_id=category_id,
            status="queued",
            idempotency_key=idempotency_key,
        )
        self.session.add(ingest_run)
        self.session.add(
            AuditEvent(
                actor_type="system",
                actor_id="api",
                action="ingest_run.created",
                subject_id=ingest_run.id,
                metadata_json={
                    "source": source,
                    "geo": geo,
                    "hours": hours,
                    "category_id": category_id,
                },
            )
        )
        self.session.commit()
        self.session.refresh(ingest_run)
        return ingest_run

    def list_ingest_runs(self, limit: int = 20) -> list[IngestRun]:
        statement = select(IngestRun).order_by(IngestRun.created_at.desc()).limit(limit)
        return list(self.session.scalars(statement))

