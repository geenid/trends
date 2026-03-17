from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
from time import perf_counter
from typing import Any

import httpx

from core.config import Settings, get_settings
from core.logging import get_logger
from db.models import IngestRun, IngestRunStatus
from db.repository import Repository
from pipelines.monitoring.service import record_audit_event
from schemas.ingest import IngestRunRequest, TopicSignal

logger = get_logger(__name__)

SERPAPI_BASE_URL = "https://serpapi.com/search"
SERPAPI_PROVIDER = "serpapi_google_trends_trending_now"


class IngestError(RuntimeError):
    pass


class InvalidIngestRequestError(IngestError):
    pass


class SerpApiConfigurationError(IngestError):
    pass


class SerpApiClientError(IngestError):
    pass


class SerpApiTrendingNowClient:
    def __init__(
        self,
        *,
        api_key: str,
        base_url: str = SERPAPI_BASE_URL,
        timeout: float = 30.0,
        max_attempts: int = 3,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.api_key = api_key
        self.base_url = base_url
        self.timeout = timeout
        self.max_attempts = max_attempts
        self.transport = transport

    def fetch_trending_now(self, request: IngestRunRequest) -> dict[str, Any]:
        if not self.api_key:
            raise SerpApiConfigurationError("SERPAPI_API_KEY is not configured.")

        params: dict[str, Any] = {
            "engine": "google_trends_trending_now",
            "geo": request.geo,
            "hours": request.hours,
            "api_key": self.api_key,
        }
        if request.category_id is not None:
            params["category_id"] = request.category_id

        last_error: Exception | None = None

        with httpx.Client(timeout=self.timeout, transport=self.transport) as client:
            for attempt in range(1, self.max_attempts + 1):
                try:
                    response = client.get(self.base_url, params=params)
                    response.raise_for_status()
                    payload = response.json()
                    if "error" in payload:
                        raise SerpApiClientError(str(payload["error"]))
                    return payload
                except (httpx.RequestError, httpx.HTTPStatusError, ValueError, SerpApiClientError) as exc:
                    last_error = exc
                    if isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code == 400:
                        raise InvalidIngestRequestError(build_serpapi_400_message(exc)) from exc
                    is_retryable = not isinstance(exc, SerpApiClientError) or (
                        isinstance(exc, httpx.HTTPStatusError)
                        and exc.response.status_code >= 500
                    )
                    if attempt >= self.max_attempts or not is_retryable:
                        break

        raise SerpApiClientError("SerpApi Trending Now request failed.") from last_error


def build_serpapi_client(
    settings: Settings | None = None,
    *,
    transport: httpx.BaseTransport | None = None,
) -> SerpApiTrendingNowClient:
    resolved_settings = settings or get_settings()
    return SerpApiTrendingNowClient(
        api_key=resolved_settings.serpapi_api_key,
        transport=transport,
    )


def normalize_trending_now_response(
    payload: dict[str, Any],
    *,
    request: IngestRunRequest,
    ingest_run_id: str,
) -> list[TopicSignal]:
    captured_at = parse_captured_at(payload.get("search_metadata", {}).get("created_at"))
    search_metadata = payload.get("search_metadata", {})
    trend_entries = payload.get("trending_searches") or payload.get("trending_topics") or []
    normalized_signals: list[TopicSignal] = []
    seen_topic_ids: set[str] = set()

    for index, entry in enumerate(trend_entries):
        title = extract_trend_title(entry)
        if title is None:
            continue

        topic_id = build_topic_id(
            provider=request.source,
            geo=request.geo,
            hours=request.hours,
            title=title,
        )
        if topic_id in seen_topic_ids:
            continue

        seen_topic_ids.add(topic_id)
        normalized_signals.append(
            TopicSignal(
                topic_id=topic_id,
                title=title,
                geo=request.geo,
                hours_window=request.hours,
                captured_at=captured_at,
                provider=SERPAPI_PROVIDER,
                provider_signal=entry,
                source_payload_ref=build_source_payload_ref(
                    search_metadata=search_metadata,
                    ingest_run_id=ingest_run_id,
                    signal_index=index,
                ),
            )
        )

    return normalized_signals


def run_ingest(
    request: IngestRunRequest,
    repository: Repository,
    *,
    client: SerpApiTrendingNowClient | None = None,
) -> IngestRun:
    ingest_run, created = repository.get_or_create_ingest_run(
        source=request.source,
        geo=request.geo,
        hours=request.hours,
        category_id=request.category_id,
    )

    if ingest_run.status == IngestRunStatus.SUCCEEDED.value and repository.count_topic_signals(
        ingest_run.id
    ) > 0:
        logger.info(
            "ingest request reused existing succeeded run ingest_run_id=%s",
            ingest_run.id,
        )
        return ingest_run

    if ingest_run.status == IngestRunStatus.RUNNING.value:
        logger.info("ingest run already running ingest_run_id=%s", ingest_run.id)
        return ingest_run

    provider_client = client or build_serpapi_client()

    if created:
        record_audit_event(
            repository,
            action="ingest_run.created",
            subject_id=ingest_run.id,
            metadata={
                "source": request.source,
                "geo": request.geo,
                "hours": request.hours,
                "category_id": request.category_id,
            },
            actor_id="api",
        )

    started_at = datetime.now(timezone.utc)
    repository.set_ingest_run_status(
        ingest_run.id,
        status=IngestRunStatus.RUNNING,
        error_message=None,
    )
    record_audit_event(
        repository,
        action="ingest_run.started",
        subject_id=ingest_run.id,
        metadata={
            "source": request.source,
            "geo": request.geo,
            "hours": request.hours,
            "category_id": request.category_id,
            "attempt_started_at": started_at.isoformat(),
        },
    )

    timer_start = perf_counter()
    try:
        payload = provider_client.fetch_trending_now(request)
        topic_signals = normalize_trending_now_response(
            payload,
            request=request,
            ingest_run_id=ingest_run.id,
        )
        if not topic_signals:
            raise IngestError("SerpApi returned an empty Trending Now result set.")

        repository.replace_topic_signals(ingest_run.id, topic_signals)
        finished_at = datetime.now(timezone.utc)
        repository.set_ingest_run_status(
            ingest_run.id,
            status=IngestRunStatus.SUCCEEDED,
            error_message=None,
            finished_at=finished_at,
        )
        record_audit_event(
            repository,
            action="ingest_run.completed",
            subject_id=ingest_run.id,
            metadata={
                "topic_count": len(topic_signals),
                "latency_ms": round((perf_counter() - timer_start) * 1000, 2),
                "provider": SERPAPI_PROVIDER,
                "provider_request_id": payload.get("search_metadata", {}).get("id"),
                "finished_at": finished_at.isoformat(),
            },
        )
        logger.info(
            "ingest run completed ingest_run_id=%s topic_count=%s",
            ingest_run.id,
            len(topic_signals),
        )
    except Exception as exc:
        finished_at = datetime.now(timezone.utc)
        repository.set_ingest_run_status(
            ingest_run.id,
            status=IngestRunStatus.FAILED,
            error_message=str(exc),
            finished_at=finished_at,
        )
        record_audit_event(
            repository,
            action="ingest_run.failed",
            subject_id=ingest_run.id,
            metadata={
                "error": str(exc),
                "provider": SERPAPI_PROVIDER,
                "finished_at": finished_at.isoformat(),
            },
        )
        logger.exception("ingest run failed ingest_run_id=%s", ingest_run.id)
        raise

    refreshed_run = repository.get_ingest_run(ingest_run.id)
    if refreshed_run is None:
        raise IngestError(f"Unable to reload ingest run {ingest_run.id}")
    return refreshed_run


def build_topic_id(*, provider: str, geo: str, hours: int, title: str) -> str:
    normalized_title = " ".join(title.casefold().split())
    return sha256(f"{provider}:{geo}:{hours}:{normalized_title}".encode("utf-8")).hexdigest()


def build_source_payload_ref(
    *,
    search_metadata: dict[str, Any],
    ingest_run_id: str,
    signal_index: int,
) -> str:
    metadata_id = search_metadata.get("id") or ingest_run_id
    return f"serpapi://google_trends_trending_now/{metadata_id}#signal-{signal_index}"


def extract_trend_title(entry: dict[str, Any]) -> str | None:
    candidates = (
        entry.get("query"),
        entry.get("title"),
        entry.get("keyword"),
        entry.get("name"),
    )
    for candidate in candidates:
        if isinstance(candidate, str):
            title = candidate.strip()
            if title:
                return title
    return None


def parse_captured_at(raw_value: Any) -> datetime:
    if isinstance(raw_value, str):
        try:
            return datetime.fromisoformat(raw_value.replace(" UTC", "+00:00"))
        except ValueError:
            logger.warning("unable to parse serpapi captured_at value=%s", raw_value)
    return datetime.now(timezone.utc)


def build_serpapi_400_message(exc: httpx.HTTPStatusError) -> str:
    provider_message = exc.response.text.strip()
    if provider_message:
        return f"Invalid SerpApi Trending Now request: {provider_message}"
    return (
        "Invalid SerpApi Trending Now request. Use geo as a two-letter uppercase code, "
        "hours as one of 4, 24, 48, or 168, and omit category_id unless you have a valid positive value."
    )
