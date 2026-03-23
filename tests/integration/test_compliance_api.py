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
    ComplianceDecisionRecord,
    ComplianceRun,
    DraftPackRecord,
    GenerationRun,
    GenerationRunStatus,
    IngestRun,
    IngestRunStatus,
    RankedTopic,
    ScoringRun,
    ScoringRunStatus,
    TopicSignal,
)
from db.repository import Repository


def test_post_compliance_run_persists_decisions_idempotently(tmp_path) -> None:
    database_path = tmp_path / "compliance.db"
    engine = create_engine(f"sqlite+pysqlite:///{database_path}", future=True)
    testing_sessionmaker = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
    Base.metadata.create_all(engine)

    generation_run_id, draft_id = seed_succeeded_generation_run(engine)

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
                "generation_run_id": generation_run_id,
                "policy_version": "policy_gate_v1",
                "check_version": "manual_checks_v1",
                "asset_plans": [
                    {
                        "draft_id": draft_id,
                        "asset_plan": {
                            "asset_sources": [{"kind": "owned"}],
                            "uses_tts": True,
                            "uses_synthetic_visuals": True,
                            "affiliate_links_present": True,
                            "copyright_safe_assets_confirmed": True,
                        },
                    }
                ],
            }
            first_response = client.post("/compliance/runs", json=payload)
            second_response = client.post("/compliance/runs", json=payload)

        assert first_response.status_code == 201
        assert second_response.status_code == 201

        first_body = first_response.json()
        second_body = second_response.json()

        assert first_body["id"] == second_body["id"]
        assert first_body["status"] == "succeeded"

        with Session(engine) as session:
            compliance_runs = list(
                session.scalars(select(ComplianceRun).order_by(ComplianceRun.created_at.asc()))
            )
            decisions = list(
                session.scalars(
                    select(ComplianceDecisionRecord).order_by(ComplianceDecisionRecord.created_at.asc())
                )
            )
            audit_actions = list(session.scalars(select(AuditEvent.action).order_by(AuditEvent.created_at.asc())))

        assert len(compliance_runs) == 1
        assert len(decisions) == 1
        assert decisions[0].status == "pass"
        assert decisions[0].draft_pack_id == draft_id
        assert decisions[0].policy_version == "policy_gate_v1"
        assert decisions[0].check_version == "manual_checks_v1"
        assert "affiliate_or_sponsored_disclosure" in decisions[0].required_disclosures
        assert "youtube_altered_or_synthetic_content" in decisions[0].required_labels
        assert audit_actions == [
            "compliance_run.created",
            "compliance_run.started",
            "compliance_run.completed",
        ]
    finally:
        app.dependency_overrides.clear()


def test_post_compliance_run_rejects_unknown_draft_asset_plan(tmp_path) -> None:
    database_path = tmp_path / "compliance-invalid.db"
    engine = create_engine(f"sqlite+pysqlite:///{database_path}", future=True)
    testing_sessionmaker = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
    Base.metadata.create_all(engine)

    generation_run_id, _ = seed_succeeded_generation_run(engine)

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
                "/compliance/runs",
                json={
                    "generation_run_id": generation_run_id,
                    "asset_plans": [
                        {
                            "draft_id": "missing-draft",
                            "asset_plan": {"copyright_safe_assets_confirmed": True},
                        }
                    ],
                },
            )

        assert response.status_code == 400
    finally:
        app.dependency_overrides.clear()


def seed_succeeded_generation_run(engine) -> tuple[str, str]:
    now = datetime.now(timezone.utc)
    with Session(engine) as session:
        ingest_run = IngestRun(
            source="serpapi_trending_now",
            geo="NL",
            hours=24,
            category_id=None,
            status=IngestRunStatus.SUCCEEDED.value,
            idempotency_key="ingest-succeeded-for-compliance",
            started_at=now,
            finished_at=now,
        )
        session.add(ingest_run)
        session.commit()
        session.refresh(ingest_run)

        topic_signal = TopicSignal(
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
        session.add(topic_signal)
        session.commit()
        session.refresh(topic_signal)

        scoring_run = ScoringRun(
            ingest_run_id=ingest_run.id,
            status=ScoringRunStatus.SUCCEEDED.value,
            scoring_version="heuristic_v1",
            idempotency_key="succeeded-scoring-run-for-compliance",
            started_at=now,
            finished_at=now,
        )
        session.add(scoring_run)
        session.commit()
        session.refresh(scoring_run)

        ranked_topic = RankedTopic(
            scoring_run_id=scoring_run.id,
            topic_signal_id=topic_signal.id,
            topic_id="topic-1",
            score=0.91,
            score_breakdown={"freshness": 1.0},
            novelty_cluster_id="openai-agents",
            risk_level="low",
            feasibility="high",
            selected_for_generation=True,
            created_at=now,
            updated_at=now,
        )
        session.add(ranked_topic)
        session.commit()
        session.refresh(ranked_topic)

        generation_run = GenerationRun(
            scoring_run_id=scoring_run.id,
            status=GenerationRunStatus.SUCCEEDED.value,
            generation_format="short",
            platform_target="youtube",
            tone="informative",
            language="en",
            prompt_version="draft_pack_v1",
            provider_name="internal_template",
            model_version="template_v1",
            idempotency_key="generation-run-for-compliance",
            started_at=now,
            finished_at=now,
        )
        session.add(generation_run)
        session.commit()
        session.refresh(generation_run)

        draft_pack = DraftPackRecord(
            id="draft-pack-1",
            generation_run_id=generation_run.id,
            ranked_topic_id=ranked_topic.id,
            scoring_run_id=scoring_run.id,
            ingest_run_id=ingest_run.id,
            topic_id="topic-1",
            lifecycle_state="DRAFTED",
            generation_format="short",
            platform_target="youtube",
            tone="informative",
            language="en",
            hook="OpenAI Agents is trending.",
            outline=["Lead", "Explain", "Close"],
            script="Explain the trend.",
            titles=["OpenAI Agents explained"],
            captions=["Trend brief"],
            tags=["youtube", "trend"],
            cta="Review before publish.",
            compliance_hints={
                "disclosure_hint": "Add sponsor or affiliate disclosure only if a commercial relationship exists.",
                "altered_content_check": True,
                "copyright_check": "Use only owned, licensed, or otherwise permitted media assets.",
            },
            prompt_version="draft_pack_v1",
            provider_name="internal_template",
            model_version="template_v1",
            idempotency_key="draft-pack-for-compliance",
            created_at=now,
            updated_at=now,
        )
        session.add(draft_pack)
        session.commit()
        return generation_run.id, draft_pack.id
