from collections.abc import Generator

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from api.app import app
from api.dependencies import repository_dependency
from db.base import Base
from db.models import AuditEvent, TopicSignal
from db.repository import Repository


class FakeSerpApiClient:
    def __init__(self, payload: dict):
        self.payload = payload
        self.calls = 0

    def fetch_trending_now(self, request) -> dict:
        self.calls += 1
        return self.payload


class FailingSerpApiClient:
    def fetch_trending_now(self, request) -> dict:
        raise AssertionError("client should not be called for invalid request payloads")


def test_post_ingest_run_fetches_and_persists_signals_idempotently(monkeypatch, tmp_path) -> None:
    database_path = tmp_path / "test.db"
    engine = create_engine(f"sqlite+pysqlite:///{database_path}", future=True)
    testing_sessionmaker = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
    Base.metadata.create_all(engine)

    fake_client = FakeSerpApiClient(
        payload={
            "search_metadata": {
                "id": "search-xyz",
                "created_at": "2026-03-17 09:00:00 UTC",
            },
            "trending_searches": [
                {"query": "AI video", "traffic": "100K+"},
                {"query": "AI video", "traffic": "95K+"},
                {"query": "YouTube Shorts", "traffic": "80K+"},
            ],
        }
    )

    def repository_override() -> Generator[Repository, None, None]:
        session = testing_sessionmaker()
        try:
            yield Repository(session)
        finally:
            session.close()

    monkeypatch.setattr("pipelines.ingest.service.build_serpapi_client", lambda: fake_client)
    app.dependency_overrides[repository_dependency] = repository_override

    try:
        with TestClient(app) as client:
            payload = {"geo": "NL", "hours": 24, "source": "serpapi_trending_now"}

            first_response = client.post("/ingest/runs", json=payload)
            second_response = client.post("/ingest/runs", json=payload)

        assert first_response.status_code == 201
        assert second_response.status_code == 201

        first_body = first_response.json()
        second_body = second_response.json()

        assert first_body["id"] == second_body["id"]
        assert first_body["status"] == "succeeded"
        assert first_body["error_message"] is None
        assert fake_client.calls == 1

        with Session(engine) as session:
            topic_signals = list(session.scalars(select(TopicSignal)))
            audit_actions = list(session.scalars(select(AuditEvent.action).order_by(AuditEvent.created_at.asc())))

        assert len(topic_signals) == 2
        assert {signal.title for signal in topic_signals} == {"AI video", "YouTube Shorts"}
        assert audit_actions == [
            "ingest_run.created",
            "ingest_run.started",
            "ingest_run.completed",
        ]
    finally:
        app.dependency_overrides.clear()


def test_post_ingest_run_rejects_invalid_payload_before_calling_serpapi(monkeypatch, tmp_path) -> None:
    database_path = tmp_path / "validation.db"
    engine = create_engine(f"sqlite+pysqlite:///{database_path}", future=True)
    testing_sessionmaker = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
    Base.metadata.create_all(engine)

    def repository_override() -> Generator[Repository, None, None]:
        session = testing_sessionmaker()
        try:
            yield Repository(session)
        finally:
            session.close()

    monkeypatch.setattr("pipelines.ingest.service.build_serpapi_client", lambda: FailingSerpApiClient())
    app.dependency_overrides[repository_dependency] = repository_override

    try:
        with TestClient(app) as client:
            response = client.post(
                "/ingest/runs",
                json={"geo": "string", "hours": 0, "category_id": 0, "source": "serpapi_trending_now"},
            )

        assert response.status_code == 422
    finally:
        app.dependency_overrides.clear()
