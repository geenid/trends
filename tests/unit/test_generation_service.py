from datetime import datetime, timezone

from db.models import RankedTopic, TopicSignal
from pipelines.generation.service import build_draft_pack, build_draft_pack_idempotency_key
from schemas.generation import GenerationRunRequest


def make_ranked_topic(*, ranked_topic_id: str, topic_id: str, title: str) -> RankedTopic:
    now = datetime.now(timezone.utc)
    topic_signal = TopicSignal(
        id=f"signal-{ranked_topic_id}",
        ingest_run_id="ingest-run-1",
        topic_id=topic_id,
        title=title,
        geo="NL",
        hours_window=24,
        captured_at=now,
        provider="serpapi_google_trends_trending_now",
        provider_signal={"query": title},
        source_payload_ref=f"serpapi://signal/{ranked_topic_id}",
        created_at=now,
        updated_at=now,
    )
    return RankedTopic(
        id=ranked_topic_id,
        scoring_run_id="scoring-run-1",
        topic_signal_id=topic_signal.id,
        topic_id=topic_id,
        score=0.92,
        score_breakdown={"freshness": 1.0},
        novelty_cluster_id="openai-agents",
        risk_level="low",
        feasibility="high",
        selected_for_generation=True,
        topic_signal=topic_signal,
        created_at=now,
        updated_at=now,
    )


def test_build_draft_pack_captures_traceability_fields() -> None:
    ranked_topic = make_ranked_topic(
        ranked_topic_id="ranked-topic-1",
        topic_id="topic-1",
        title="OpenAI Agents",
    )
    request = GenerationRunRequest(
        scoring_run_id="scoring-run-1",
        profile={
            "format": "short",
            "platform_target": "youtube",
            "tone": "informative",
            "language": "en",
        },
        prompt_version="draft_pack_v1",
        provider_name="internal_template",
        model_version="template_v1",
    )

    draft_pack = build_draft_pack(ranked_topic=ranked_topic, request=request)
    idempotency_key = build_draft_pack_idempotency_key(
        ranked_topic_id=ranked_topic.id,
        request=request,
    )

    assert draft_pack.topic_id == "topic-1"
    assert draft_pack.prompt_version == "draft_pack_v1"
    assert draft_pack.provider_name == "internal_template"
    assert draft_pack.model_version == "template_v1"
    assert "OpenAI Agents" in draft_pack.script
    assert draft_pack.compliance_hints["altered_content_check"] is True
    assert len(idempotency_key) == 64
