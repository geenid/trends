from datetime import datetime, timezone

from db.models import TopicSignal
from pipelines.scoring.service import score_topic_signals


def make_topic_signal(
    *,
    signal_id: str,
    topic_id: str,
    title: str,
    geo: str = "NL",
    hours_window: int = 24,
) -> TopicSignal:
    now = datetime.now(timezone.utc)
    return TopicSignal(
        id=signal_id,
        ingest_run_id="ingest-run-1",
        topic_id=topic_id,
        title=title,
        geo=geo,
        hours_window=hours_window,
        captured_at=now,
        provider="serpapi_google_trends_trending_now",
        provider_signal={"query": title},
        source_payload_ref=f"serpapi://topic/{signal_id}",
        created_at=now,
        updated_at=now,
    )


def test_score_topic_signals_deduplicates_and_skips_high_risk_selection() -> None:
    topic_signals = [
        make_topic_signal(signal_id="1", topic_id="topic-1", title="OpenAI Agents", hours_window=4),
        make_topic_signal(signal_id="2", topic_id="topic-2", title="  openai   agents  ", hours_window=24),
        make_topic_signal(signal_id="3", topic_id="topic-3", title="Election war update", hours_window=4),
        make_topic_signal(signal_id="4", topic_id="topic-4", title="YouTube growth tips", hours_window=24),
    ]

    ranked_topics = score_topic_signals(topic_signals, selection_limit=5)

    assert len(ranked_topics) == 3
    assert ranked_topics[0].topic_signal_id == "1"
    assert ranked_topics[0].selected_for_generation is True

    high_risk_topic = next(topic for topic in ranked_topics if topic.topic_signal_id == "3")
    assert high_risk_topic.risk_level == "high"
    assert high_risk_topic.selected_for_generation is False
    assert high_risk_topic.novelty_cluster_id == "election-war-update"
