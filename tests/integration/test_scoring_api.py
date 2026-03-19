from collections.abc import Generator
from datetime import datetime, timezone

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from api.app import app
from api.dependencies import repository_dependency
from db.base import Base
from db.models import AuditEvent, IngestRun, IngestRunStatus, RankedTopic, TopicSignal
from db.repository import Repository


def test_post_scoring_run_scores_ingest_topics_idempotently(tmp_path) -> None:
    database_path = tmp_path / "scoring.db"
    engine = create_engine(f"sqlite+pysqlite:///{database_path}", future=True)
    testing_sessionmaker = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
    Base.metadata.create_all(engine)

    ingest_run_id = seed_succeeded_ingest_run(engine)

    def repository_override() -> Generator[Repository, None, None]:
        session = testing_sessionmaker()
        try:
            yield Repository(session)
        finally:
            session.close()

    app.dependency_overrides[repository_dependency] = repository_override

    try:
        with TestClient(app) as client:
            payload = {"ingest_run_id": ingest_run_id, "scoring_version": "heuristic_v1"}
            first_response = client.post("/scoring/runs", json=payload)
            second_response = client.post("/scoring/runs", json=payload)

        assert first_response.status_code == 201
        assert second_response.status_code == 201

        first_body = first_response.json()
        second_body = second_response.json()

        assert first_body["id"] == second_body["id"]
        assert first_body["status"] == "succeeded"

        with Session(engine) as session:
            ranked_topics = list(session.scalars(select(RankedTopic).order_by(RankedTopic.score.desc())))
            audit_actions = list(session.scalars(select(AuditEvent.action).order_by(AuditEvent.created_at.asc())))

        assert len(ranked_topics) == 2
        assert ranked_topics[0].selected_for_generation is True
        assert audit_actions == [
            "scoring_run.created",
            "scoring_run.started",
            "scoring_run.completed",
        ]
    finally:
        app.dependency_overrides.clear()


def test_post_scoring_run_rejects_non_succeeded_ingest_run(tmp_path) -> None:
    database_path = tmp_path / "scoring-invalid.db"
    engine = create_engine(f"sqlite+pysqlite:///{database_path}", future=True)
    testing_sessionmaker = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
    Base.metadata.create_all(engine)

    with Session(engine) as session:
        ingest_run = IngestRun(
            source="serpapi_trending_now",
            geo="NL",
            hours=24,
            category_id=None,
            status=IngestRunStatus.FAILED.value,
            idempotency_key="failed-run",
        )
        session.add(ingest_run)
        session.commit()
        session.refresh(ingest_run)
        ingest_run_id = ingest_run.id

    def repository_override() -> Generator[Repository, None, None]:
        session = testing_sessionmaker()
        try:
            yield Repository(session)
        finally:
            session.close()

    app.dependency_overrides[repository_dependency] = repository_override

    try:
        with TestClient(app) as client:
            response = client.post(
                "/scoring/runs",
                json={"ingest_run_id": ingest_run_id, "scoring_version": "heuristic_v1"},
            )

        assert response.status_code == 400
    finally:
        app.dependency_overrides.clear()


def seed_succeeded_ingest_run(engine) -> str:
    now = datetime.now(timezone.utc)
    with Session(engine) as session:
        ingest_run = IngestRun(
            source="serpapi_trending_now",
            geo="NL",
            hours=24,
            category_id=None,
            status=IngestRunStatus.SUCCEEDED.value,
            idempotency_key="ingest-succeeded-1",
            started_at=now,
            finished_at=now,
        )
        session.add(ingest_run)
        session.commit()
        session.refresh(ingest_run)

        session.add_all(
            [
                TopicSignal(
                    ingest_run_id=ingest_run.id,
                    topic_id="topic-1",
                    title="OpenAI Agents",
                    geo="NL",
                    hours_window=24,
                    captured_at=now,
                    provider="serpapi_google_trends_trending_now",
                    provider_signal={"query": "OpenAI Agents"},
                    source_payload_ref="serpapi://signal/1",
                    created_at=now,
                    updated_at=now,
                ),
                TopicSignal(
                    ingest_run_id=ingest_run.id,
                    topic_id="topic-2",
                    title="Election update",
                    geo="NL",
                    hours_window=4,
                    captured_at=now,
                    provider="serpapi_google_trends_trending_now",
                    provider_signal={"query": "Election update"},
                    source_payload_ref="serpapi://signal/2",
                    created_at=now,
                    updated_at=now,
                ),
            ]
        )
        session.commit()
        return ingest_run.id
