from collections.abc import Generator
from datetime import datetime, timezone

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from api.app import app
from api.dependencies import repository_dependency
from db.base import Base
from db.models import (
    AuditEvent,
    DraftPackRecord,
    IngestRun,
    IngestRunStatus,
    RankedTopic,
    ScoringRun,
    ScoringRunStatus,
    TopicSignal,
)
from db.repository import Repository


def test_post_generation_run_persists_selected_draft_packs_idempotently(tmp_path) -> None:
    database_path = tmp_path / "generation.db"
    engine = create_engine(f"sqlite+pysqlite:///{database_path}", future=True)
    testing_sessionmaker = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
    Base.metadata.create_all(engine)

    scoring_run_id = seed_succeeded_scoring_run(engine)

    def repository_override() -> Generator[Repository, None, None]:
        session = testing_sessionmaker()
        try:
            yield Repository(session)
        finally:
            session.close()

    app.dependency_overrides[repository_dependency] = repository_override

    try:
        with TestClient(app) as client:
            payload = {
                "scoring_run_id": scoring_run_id,
                "profile": {
                    "format": "short",
                    "platform_target": "youtube",
                    "tone": "informative",
                    "language": "en",
                },
                "prompt_version": "draft_pack_v1",
                "provider_name": "internal_template",
                "model_version": "template_v1",
            }
            first_response = client.post("/generation/runs", json=payload)
            second_response = client.post("/generation/runs", json=payload)

        assert first_response.status_code == 201
        assert second_response.status_code == 201

        first_body = first_response.json()
        second_body = second_response.json()

        assert first_body["id"] == second_body["id"]
        assert first_body["status"] == "succeeded"

        with Session(engine) as session:
            draft_packs = list(
                session.scalars(select(DraftPackRecord).order_by(DraftPackRecord.created_at.asc()))
            )
            audit_actions = list(session.scalars(select(AuditEvent.action).order_by(AuditEvent.created_at.asc())))

        assert len(draft_packs) == 1
        assert draft_packs[0].topic_id == "topic-1"
        assert draft_packs[0].lifecycle_state == "DRAFTED"
        assert draft_packs[0].prompt_version == "draft_pack_v1"
        assert draft_packs[0].provider_name == "internal_template"
        assert draft_packs[0].model_version == "template_v1"
        assert audit_actions == [
            "generation_run.created",
            "generation_run.started",
            "generation_run.completed",
        ]
    finally:
        app.dependency_overrides.clear()


def test_post_generation_run_rejects_non_succeeded_scoring_run(tmp_path) -> None:
    database_path = tmp_path / "generation-invalid.db"
    engine = create_engine(f"sqlite+pysqlite:///{database_path}", future=True)
    testing_sessionmaker = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
    Base.metadata.create_all(engine)

    with Session(engine) as session:
        ingest_run = IngestRun(
            source="serpapi_trending_now",
            geo="NL",
            hours=24,
            category_id=None,
            status=IngestRunStatus.SUCCEEDED.value,
            idempotency_key="ingest-run-invalid",
        )
        session.add(ingest_run)
        session.commit()
        session.refresh(ingest_run)

        scoring_run = ScoringRun(
            ingest_run_id=ingest_run.id,
            status=ScoringRunStatus.FAILED.value,
            scoring_version="heuristic_v1",
            idempotency_key="failed-scoring-run",
        )
        session.add(scoring_run)
        session.commit()
        session.refresh(scoring_run)
        scoring_run_id = scoring_run.id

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
                "/generation/runs",
                json={"scoring_run_id": scoring_run_id},
            )

        assert response.status_code == 400
    finally:
        app.dependency_overrides.clear()


def seed_succeeded_scoring_run(engine) -> str:
    now = datetime.now(timezone.utc)
    with Session(engine) as session:
        ingest_run = IngestRun(
            source="serpapi_trending_now",
            geo="NL",
            hours=24,
            category_id=None,
            status=IngestRunStatus.SUCCEEDED.value,
            idempotency_key="ingest-succeeded-for-generation",
            started_at=now,
            finished_at=now,
        )
        session.add(ingest_run)
        session.commit()
        session.refresh(ingest_run)

        selected_signal = TopicSignal(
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
        )
        unselected_signal = TopicSignal(
            ingest_run_id=ingest_run.id,
            topic_id="topic-2",
            title="Election update",
            geo="NL",
            hours_window=24,
            captured_at=now,
            provider="serpapi_google_trends_trending_now",
            provider_signal={"query": "Election update"},
            source_payload_ref="serpapi://signal/2",
            created_at=now,
            updated_at=now,
        )
        session.add_all([selected_signal, unselected_signal])
        session.commit()
        session.refresh(selected_signal)
        session.refresh(unselected_signal)

        scoring_run = ScoringRun(
            ingest_run_id=ingest_run.id,
            status=ScoringRunStatus.SUCCEEDED.value,
            scoring_version="heuristic_v1",
            idempotency_key="succeeded-scoring-run-for-generation",
            started_at=now,
            finished_at=now,
        )
        session.add(scoring_run)
        session.commit()
        session.refresh(scoring_run)

        session.add_all(
            [
                RankedTopic(
                    scoring_run_id=scoring_run.id,
                    topic_signal_id=selected_signal.id,
                    topic_id="topic-1",
                    score=0.91,
                    score_breakdown={"freshness": 1.0},
                    novelty_cluster_id="openai-agents",
                    risk_level="low",
                    feasibility="high",
                    selected_for_generation=True,
                    created_at=now,
                    updated_at=now,
                ),
                RankedTopic(
                    scoring_run_id=scoring_run.id,
                    topic_signal_id=unselected_signal.id,
                    topic_id="topic-2",
                    score=0.42,
                    score_breakdown={"freshness": 0.4},
                    novelty_cluster_id="election-update",
                    risk_level="high",
                    feasibility="low",
                    selected_for_generation=False,
                    created_at=now,
                    updated_at=now,
                ),
            ]
        )
        session.commit()
        return scoring_run.id
