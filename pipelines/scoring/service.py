from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from time import perf_counter

from core.logging import get_logger
from db.models import IngestRunStatus, TopicSignal, ScoringRun, ScoringRunStatus
from db.repository import Repository
from pipelines.monitoring.service import record_audit_event
from schemas.scoring import RankedTopic, ScoringRunRequest

logger = get_logger(__name__)

DEFAULT_SCORING_VERSION = "heuristic_v1"
DEFAULT_GENERATION_SELECTION_LIMIT = 5
RISK_KEYWORDS = {
    "high": {
        "breaking",
        "covid",
        "crypto",
        "election",
        "health",
        "medicine",
        "politics",
        "suicide",
        "trump",
        "war",
    },
    "medium": {
        "ai",
        "finance",
        "lawsuit",
        "policy",
        "stock",
        "youtube",
    },
}


class ScoringError(RuntimeError):
    pass


class InvalidScoringRequestError(ScoringError):
    pass


@dataclass(slots=True)
class RankedTopicCandidate:
    topic_signal_id: str
    topic_id: str
    title: str
    score: float
    score_breakdown: dict
    novelty_cluster_id: str
    risk_level: str
    feasibility: str


def run_scoring(request: ScoringRunRequest, repository: Repository) -> ScoringRun:
    ingest_run = repository.get_ingest_run(request.ingest_run_id)
    if ingest_run is None:
        raise InvalidScoringRequestError(f"Unknown ingest run: {request.ingest_run_id}")
    if ingest_run.status != IngestRunStatus.SUCCEEDED.value:
        raise InvalidScoringRequestError(
            f"Ingest run {request.ingest_run_id} must be succeeded before scoring."
        )

    scoring_run, created = repository.get_or_create_scoring_run(
        ingest_run_id=request.ingest_run_id,
        scoring_version=request.scoring_version,
    )

    if scoring_run.status == ScoringRunStatus.SUCCEEDED.value and repository.count_ranked_topics(
        scoring_run.id
    ) > 0:
        logger.info("scoring request reused existing succeeded run scoring_run_id=%s", scoring_run.id)
        return scoring_run

    if scoring_run.status == ScoringRunStatus.RUNNING.value:
        logger.info("scoring run already running scoring_run_id=%s", scoring_run.id)
        return scoring_run

    if created:
        record_audit_event(
            repository,
            action="scoring_run.created",
            subject_id=scoring_run.id,
            metadata={
                "ingest_run_id": request.ingest_run_id,
                "scoring_version": request.scoring_version,
            },
            actor_id="api",
        )

    started_at = datetime.now(timezone.utc)
    repository.set_scoring_run_status(scoring_run.id, status=ScoringRunStatus.RUNNING, error_message=None)
    record_audit_event(
        repository,
        action="scoring_run.started",
        subject_id=scoring_run.id,
        metadata={
            "ingest_run_id": request.ingest_run_id,
            "scoring_version": request.scoring_version,
            "attempt_started_at": started_at.isoformat(),
        },
    )

    timer_start = perf_counter()
    try:
        topic_signals = repository.list_topic_signals_for_ingest_run(request.ingest_run_id)
        if not topic_signals:
            raise ScoringError(f"Ingest run {request.ingest_run_id} has no topic signals to score.")

        ranked_topics = score_topic_signals(
            topic_signals,
            selection_limit=DEFAULT_GENERATION_SELECTION_LIMIT,
        )
        if not ranked_topics:
            raise ScoringError("Scoring produced no ranked topics from non-empty ingest input.")

        repository.replace_ranked_topics(scoring_run.id, ranked_topics)
        finished_at = datetime.now(timezone.utc)
        repository.set_scoring_run_status(
            scoring_run.id,
            status=ScoringRunStatus.SUCCEEDED,
            error_message=None,
            finished_at=finished_at,
        )
        record_audit_event(
            repository,
            action="scoring_run.completed",
            subject_id=scoring_run.id,
            metadata={
                "ingest_run_id": request.ingest_run_id,
                "ranked_topic_count": len(ranked_topics),
                "selected_count": sum(1 for topic in ranked_topics if topic.selected_for_generation),
                "high_risk_count": sum(1 for topic in ranked_topics if topic.risk_level == "high"),
                "latency_ms": round((perf_counter() - timer_start) * 1000, 2),
                "scoring_version": request.scoring_version,
                "finished_at": finished_at.isoformat(),
            },
        )
        logger.info(
            "scoring run completed scoring_run_id=%s ranked_topic_count=%s",
            scoring_run.id,
            len(ranked_topics),
        )
    except Exception as exc:
        finished_at = datetime.now(timezone.utc)
        repository.set_scoring_run_status(
            scoring_run.id,
            status=ScoringRunStatus.FAILED,
            error_message=str(exc),
            finished_at=finished_at,
        )
        record_audit_event(
            repository,
            action="scoring_run.failed",
            subject_id=scoring_run.id,
            metadata={
                "ingest_run_id": request.ingest_run_id,
                "scoring_version": request.scoring_version,
                "error": str(exc),
                "finished_at": finished_at.isoformat(),
            },
        )
        logger.exception("scoring run failed scoring_run_id=%s", scoring_run.id)
        raise

    refreshed_run = repository.get_scoring_run(scoring_run.id)
    if refreshed_run is None:
        raise ScoringError(f"Unable to reload scoring run {scoring_run.id}")
    return refreshed_run


def score_topic_signals(
    topic_signals: list[TopicSignal],
    *,
    selection_limit: int,
) -> list[RankedTopic]:
    candidates = [build_candidate(signal) for signal in topic_signals]
    deduplicated_candidates = deduplicate_candidates(candidates)
    ranked_candidates = sorted(
        deduplicated_candidates,
        key=lambda candidate: (-candidate.score, candidate.title.casefold()),
    )
    selected_ids = select_for_generation(ranked_candidates, selection_limit=selection_limit)

    return [
        RankedTopic(
            topic_signal_id=candidate.topic_signal_id,
            topic_id=candidate.topic_id,
            score=candidate.score,
            score_breakdown=candidate.score_breakdown,
            novelty_cluster_id=candidate.novelty_cluster_id,
            risk_level=candidate.risk_level,
            feasibility=candidate.feasibility,
            selected_for_generation=candidate.topic_signal_id in selected_ids,
        )
        for candidate in ranked_candidates
    ]


def build_candidate(topic_signal: TopicSignal) -> RankedTopicCandidate:
    normalized_title = normalize_title(topic_signal.title)
    novelty_cluster_id = normalized_title.replace(" ", "-")
    risk_level, risk_score = classify_risk(topic_signal.title)
    feasibility, feasibility_score = classify_feasibility(topic_signal.title, risk_level)
    freshness_score = compute_freshness_score(topic_signal.hours_window)
    geo_fit_score = compute_geo_fit_score(topic_signal.geo)

    score_breakdown = {
        "freshness": freshness_score,
        "geo_fit": geo_fit_score,
        "novelty": 1.0,
        "feasibility": feasibility_score,
        "policy_risk": risk_score,
    }
    final_score = round(
        freshness_score * 0.35
        + geo_fit_score * 0.2
        + 1.0 * 0.15
        + feasibility_score * 0.2
        + risk_score * 0.1,
        4,
    )

    return RankedTopicCandidate(
        topic_signal_id=topic_signal.id,
        topic_id=topic_signal.topic_id,
        title=topic_signal.title,
        score=final_score,
        score_breakdown=score_breakdown,
        novelty_cluster_id=novelty_cluster_id,
        risk_level=risk_level,
        feasibility=feasibility,
    )


def deduplicate_candidates(candidates: list[RankedTopicCandidate]) -> list[RankedTopicCandidate]:
    deduped_by_cluster: dict[str, RankedTopicCandidate] = {}
    for candidate in candidates:
        existing = deduped_by_cluster.get(candidate.novelty_cluster_id)
        if existing is None or candidate.score > existing.score:
            deduped_by_cluster[candidate.novelty_cluster_id] = candidate
    return list(deduped_by_cluster.values())


def select_for_generation(
    candidates: list[RankedTopicCandidate],
    *,
    selection_limit: int,
) -> set[str]:
    selected: set[str] = set()
    for candidate in candidates:
        if candidate.risk_level == "high":
            continue
        if len(selected) >= selection_limit:
            break
        selected.add(candidate.topic_signal_id)
    return selected


def classify_risk(title: str) -> tuple[str, float]:
    title_tokens = set(normalize_title(title).split())
    if title_tokens & RISK_KEYWORDS["high"]:
        return "high", 0.1
    if title_tokens & RISK_KEYWORDS["medium"]:
        return "medium", 0.5
    return "low", 1.0


def classify_feasibility(title: str, risk_level: str) -> tuple[str, float]:
    token_count = len(normalize_title(title).split())
    if risk_level == "high":
        return "low", 0.2
    if token_count >= 8:
        return "medium", 0.6
    return "high", 1.0


def compute_freshness_score(hours_window: int) -> float:
    mapping = {
        4: 1.0,
        24: 0.85,
        48: 0.65,
        168: 0.4,
    }
    return mapping.get(hours_window, 0.2)


def compute_geo_fit_score(geo: str) -> float:
    preferred_geos = {"NL", "US", "GB", "DE"}
    return 1.0 if geo in preferred_geos else 0.8


def normalize_title(title: str) -> str:
    return " ".join(title.casefold().split())
