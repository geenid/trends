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
    ReviewDecisionRecord,
    ScoringRun,
    ScoringRunStatus,
    TopicSignal,
)
from db.repository import Repository


def test_review_candidates_and_decisions_are_persisted_idempotently(tmp_path) -> None:
    database_path = tmp_path / "review.db"
    engine = create_engine(f"sqlite+pysqlite:///{database_path}", future=True)
    testing_sessionmaker = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
    Base.metadata.create_all(engine)

    compliance_run_id, compliance_decision_id, draft_id = seed_review_ready_compliance(
        engine,
        compliance_status="pass",
    )

    def repository_override() -> Generator[Repository, None, None]:
        session = testing_sessionmaker()
        try:
            yield Repository(session)
        finally:
            session.close()

    app.dependency_overrides[repository_dependency] = repository_override

    try:
        with TestClient(app) as client:
            candidates_response = client.get(f"/review/candidates/{compliance_run_id}")
            payload = {
                "compliance_decision_id": compliance_decision_id,
                "reviewer_id": "human-reviewer",
                "status": "approved",
                "editor_notes": "Looks safe to move forward.",
                "edited_fields": {"titles": ["OpenAI Agents explained clearly"]},
            }
            first_response = client.post("/review/decisions", json=payload)
            second_response = client.post("/review/decisions", json=payload)
            decisions_response = client.get("/review/decisions")

        assert candidates_response.status_code == 200
        candidate_body = candidates_response.json()
        assert len(candidate_body) == 1
        assert candidate_body[0]["compliance_decision_ref"] == compliance_decision_id
        assert candidate_body[0]["allowed_actions"] == ["approved", "rejected", "hold"]

        assert first_response.status_code == 201
        assert second_response.status_code == 201
        assert decisions_response.status_code == 200

        first_body = first_response.json()
        second_body = second_response.json()
        decision_rows = decisions_response.json()

        assert first_body["id"] == second_body["id"]
        assert len(decision_rows) == 1
        assert decision_rows[0]["status"] == "approved"

        with Session(engine) as session:
            persisted_decisions = list(
                session.scalars(select(ReviewDecisionRecord).order_by(ReviewDecisionRecord.created_at.asc()))
            )
            updated_draft = session.get(DraftPackRecord, draft_id)
            audit_actions = list(session.scalars(select(AuditEvent.action).order_by(AuditEvent.created_at.asc())))

        assert len(persisted_decisions) == 1
        assert updated_draft is not None
        assert updated_draft.lifecycle_state == "REVIEWED"
        assert audit_actions == ["review_decision.recorded"]
    finally:
        app.dependency_overrides.clear()


def test_review_decision_rejects_approval_for_needs_review_compliance(tmp_path) -> None:
    database_path = tmp_path / "review-invalid.db"
    engine = create_engine(f"sqlite+pysqlite:///{database_path}", future=True)
    testing_sessionmaker = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
    Base.metadata.create_all(engine)

    _, compliance_decision_id, _ = seed_review_ready_compliance(
        engine,
        compliance_status="needs_review",
    )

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
                "/review/decisions",
                json={
                    "compliance_decision_id": compliance_decision_id,
                    "reviewer_id": "human-reviewer",
                    "status": "approved",
                },
            )

        assert response.status_code == 400
    finally:
        app.dependency_overrides.clear()


def seed_review_ready_compliance(engine, *, compliance_status: str) -> tuple[str, str, str]:
    now = datetime.now(timezone.utc)
    with Session(engine) as session:
        ingest_run = IngestRun(
            source="serpapi_trending_now",
            geo="NL",
            hours=24,
            category_id=None,
            status=IngestRunStatus.SUCCEEDED.value,
            idempotency_key=f"ingest-review-{compliance_status}",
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
            source_payload_ref="serpapi://signal/review-1",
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
            idempotency_key=f"scoring-review-{compliance_status}",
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
            idempotency_key=f"generation-review-{compliance_status}",
            started_at=now,
            finished_at=now,
        )
        session.add(generation_run)
        session.commit()
        session.refresh(generation_run)

        draft_pack = DraftPackRecord(
            id=f"draft-pack-{compliance_status}",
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
            },
            prompt_version="draft_pack_v1",
            provider_name="internal_template",
            model_version="template_v1",
            idempotency_key=f"draft-review-{compliance_status}",
            created_at=now,
            updated_at=now,
        )
        session.add(draft_pack)
        session.commit()
        session.refresh(draft_pack)

        compliance_run = ComplianceRun(
            generation_run_id=generation_run.id,
            scoring_run_id=scoring_run.id,
            ingest_run_id=ingest_run.id,
            status="succeeded",
            policy_version="policy_gate_v1",
            check_version="manual_checks_v1",
            idempotency_key=f"compliance-run-review-{compliance_status}",
            started_at=now,
            finished_at=now,
            created_at=now,
            updated_at=now,
        )
        session.add(compliance_run)
        session.commit()
        session.refresh(compliance_run)

        compliance_decision = ComplianceDecisionRecord(
            id=f"compliance-decision-{compliance_status}",
            compliance_run_id=compliance_run.id,
            draft_pack_id=draft_pack.id,
            generation_run_id=generation_run.id,
            ranked_topic_id=ranked_topic.id,
            scoring_run_id=scoring_run.id,
            ingest_run_id=ingest_run.id,
            topic_id="topic-1",
            status=compliance_status,
            flags=[],
            required_disclosures=["affiliate_or_sponsored_disclosure"],
            required_labels=["youtube_altered_or_synthetic_content"],
            rationale={"checks": {"copyright": {"status": compliance_status}}},
            asset_plan={"asset_sources": [{"kind": "owned"}]},
            policy_version="policy_gate_v1",
            check_version="manual_checks_v1",
            idempotency_key=f"compliance-decision-review-{compliance_status}",
            created_at=now,
            updated_at=now,
        )
        session.add(compliance_decision)
        session.commit()
        return compliance_run.id, compliance_decision.id, draft_pack.id
