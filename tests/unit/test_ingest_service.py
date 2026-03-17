from schemas.ingest import IngestRunRequest
from pipelines.ingest.service import normalize_trending_now_response


def test_normalize_trending_now_response_deduplicates_titles() -> None:
    payload = {
        "search_metadata": {
            "id": "search-123",
            "created_at": "2026-03-17 08:30:00 UTC",
        },
        "trending_searches": [
            {"query": "OpenAI Agents", "traffic": "200K+"},
            {"query": "  openai   agents  ", "traffic": "180K+"},
            {"title": "SerpApi"},
        ],
    }
    request = IngestRunRequest(geo="NL", hours=24)

    signals = normalize_trending_now_response(
        payload,
        request=request,
        ingest_run_id="run-1",
    )

    assert len(signals) == 2
    assert [signal.title for signal in signals] == ["OpenAI Agents", "SerpApi"]
    assert all(signal.provider == "serpapi_google_trends_trending_now" for signal in signals)
    assert signals[0].source_payload_ref == "serpapi://google_trends_trending_now/search-123#signal-0"
    assert signals[0].captured_at.isoformat() == "2026-03-17T08:30:00+00:00"
