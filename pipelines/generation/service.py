from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
from time import perf_counter

from core.logging import get_logger
from db.models import GenerationRun, GenerationRunStatus, RankedTopic, ScoringRunStatus
from db.repository import Repository
from pipelines.monitoring.service import record_audit_event
from schemas.generation import DraftPack, GenerationRunRequest

logger = get_logger(__name__)


class GenerationError(RuntimeError):
    pass


class InvalidGenerationRequestError(GenerationError):
    pass


def run_generation(request: GenerationRunRequest, repository: Repository) -> GenerationRun:
    scoring_run = repository.get_scoring_run(request.scoring_run_id)
    if scoring_run is None:
        raise InvalidGenerationRequestError(f"Unknown scoring run: {request.scoring_run_id}")
    if scoring_run.status != ScoringRunStatus.SUCCEEDED.value:
        raise InvalidGenerationRequestError(
            f"Scoring run {request.scoring_run_id} must be succeeded before generation."
        )

    generation_run, created = repository.get_or_create_generation_run(request=request)
    selected_topics = repository.list_selected_ranked_topics(request.scoring_run_id)

    if generation_run.status == GenerationRunStatus.SUCCEEDED.value and repository.count_draft_packs(
        generation_run.id
    ) == len(selected_topics):
        logger.info(
            "generation request reused existing succeeded run generation_run_id=%s",
            generation_run.id,
        )
        return generation_run

    if generation_run.status == GenerationRunStatus.RUNNING.value:
        logger.info("generation run already running generation_run_id=%s", generation_run.id)
        return generation_run

    if created:
        record_audit_event(
            repository,
            action="generation_run.created",
            subject_id=generation_run.id,
            metadata={
                "scoring_run_id": request.scoring_run_id,
                "profile": request.profile.model_dump(),
                "prompt_version": request.prompt_version,
                "provider_name": request.provider_name,
                "model_version": request.model_version,
            },
            actor_id="api",
        )

    started_at = datetime.now(timezone.utc)
    repository.set_generation_run_status(
        generation_run.id,
        status=GenerationRunStatus.RUNNING,
        error_message=None,
    )
    record_audit_event(
        repository,
        action="generation_run.started",
        subject_id=generation_run.id,
        metadata={
            "scoring_run_id": request.scoring_run_id,
            "selected_topic_count": len(selected_topics),
            "profile": request.profile.model_dump(),
            "prompt_version": request.prompt_version,
            "provider_name": request.provider_name,
            "model_version": request.model_version,
            "attempt_started_at": started_at.isoformat(),
        },
    )

    timer_start = perf_counter()
    try:
        if not selected_topics:
            raise GenerationError(
                f"Scoring run {request.scoring_run_id} has no selected ranked topics for generation."
            )

        draft_pack_count = 0
        for ranked_topic in selected_topics:
            idempotency_key = build_draft_pack_idempotency_key(
                ranked_topic_id=ranked_topic.id,
                request=request,
            )
            existing_draft = repository.get_draft_pack_by_idempotency_key(idempotency_key)
            if existing_draft is None:
                draft_pack = build_draft_pack(ranked_topic=ranked_topic, request=request)
                repository.create_draft_pack(
                    generation_run_id=generation_run.id,
                    ranked_topic_id=ranked_topic.id,
                    scoring_run_id=ranked_topic.scoring_run_id,
                    ingest_run_id=scoring_run.ingest_run_id,
                    draft_pack=draft_pack,
                    idempotency_key=idempotency_key,
                    generation_request=request,
                )
            draft_pack_count += 1

        finished_at = datetime.now(timezone.utc)
        repository.set_generation_run_status(
            generation_run.id,
            status=GenerationRunStatus.SUCCEEDED,
            error_message=None,
            finished_at=finished_at,
        )
        record_audit_event(
            repository,
            action="generation_run.completed",
            subject_id=generation_run.id,
            metadata={
                "scoring_run_id": request.scoring_run_id,
                "draft_pack_count": draft_pack_count,
                "selected_topic_count": len(selected_topics),
                "latency_ms": round((perf_counter() - timer_start) * 1000, 2),
                "prompt_version": request.prompt_version,
                "provider_name": request.provider_name,
                "model_version": request.model_version,
                "finished_at": finished_at.isoformat(),
            },
        )
        logger.info(
            "generation run completed generation_run_id=%s draft_pack_count=%s",
            generation_run.id,
            draft_pack_count,
        )
    except Exception as exc:
        finished_at = datetime.now(timezone.utc)
        repository.set_generation_run_status(
            generation_run.id,
            status=GenerationRunStatus.FAILED,
            error_message=str(exc),
            finished_at=finished_at,
        )
        record_audit_event(
            repository,
            action="generation_run.failed",
            subject_id=generation_run.id,
            metadata={
                "scoring_run_id": request.scoring_run_id,
                "prompt_version": request.prompt_version,
                "provider_name": request.provider_name,
                "model_version": request.model_version,
                "error": str(exc),
                "finished_at": finished_at.isoformat(),
            },
        )
        logger.exception("generation run failed generation_run_id=%s", generation_run.id)
        raise

    refreshed_run = repository.get_generation_run(generation_run.id)
    if refreshed_run is None:
        raise GenerationError(f"Unable to reload generation run {generation_run.id}")
    return refreshed_run


def build_draft_pack(*, ranked_topic: RankedTopic, request: GenerationRunRequest) -> DraftPack:
    topic_title = ranked_topic.topic_signal.title.strip()
    topic_slug = ranked_topic.novelty_cluster_id.replace("-", " ")
    format_descriptor = "60 second short" if request.profile.format == "short" else "3 minute explainer"
    hook = f"{topic_title}: here is the signal behind the trend and why it matters now."
    outline = [
        f"Lead with the core trend: {topic_title}.",
        f"Explain the relevance for {request.profile.platform_target} viewers in {request.profile.language}.",
        "Close with one clear takeaway and a review-friendly call to action.",
    ]
    script = (
        f"Create a {format_descriptor} in a {request.profile.tone} tone about {topic_title}. "
        f"Open with the trend signal, explain what audiences should know about {topic_slug}, "
        f"and avoid unsupported claims. Reference that this draft came from a ranked trend topic "
        f"and should be edited by a human before publishing."
    )
    titles = [
        f"{topic_title}: what changed today",
        f"Why {topic_title} is trending right now",
        f"{topic_title} explained in under a minute",
    ]
    captions = [
        f"Trend brief: {topic_title}",
        "Human review required before publish.",
    ]
    tags = build_tags(topic_title, request.profile.platform_target)
    cta = "Review the draft, verify claims, and approve only if the sourcing is safe."
    compliance_hints = {
        "disclosure_hint": "Add sponsor or affiliate disclosure only if a commercial relationship exists.",
        "altered_content_check": request.profile.platform_target == "youtube",
        "copyright_check": "Use only owned, licensed, or otherwise permitted media assets.",
        "risk_level": ranked_topic.risk_level,
        "feasibility": ranked_topic.feasibility,
    }
    draft_id = sha256(
        (
            f"{ranked_topic.id}:{request.profile.model_dump_json()}:{request.prompt_version}:"
            f"{request.provider_name}:{request.model_version}"
        ).encode("utf-8")
    ).hexdigest()[:36]

    return DraftPack(
        draft_id=draft_id,
        topic_id=ranked_topic.topic_id,
        hook=hook,
        outline=outline,
        script=script,
        titles=titles,
        captions=captions,
        tags=tags,
        cta=cta,
        compliance_hints=compliance_hints,
        prompt_version=request.prompt_version,
        provider_name=request.provider_name,
        model_version=request.model_version,
    )


def build_draft_pack_idempotency_key(*, ranked_topic_id: str, request: GenerationRunRequest) -> str:
    return sha256(
        (
            f"{ranked_topic_id}:{request.profile.model_dump_json()}:{request.prompt_version}:"
            f"{request.provider_name}:{request.model_version}"
        ).encode("utf-8")
    ).hexdigest()


def build_tags(topic_title: str, platform_target: str) -> list[str]:
    normalized_tokens = topic_title.casefold().replace("-", " ").split()
    deduped_tokens: list[str] = []
    for token in normalized_tokens:
        cleaned = "".join(ch for ch in token if ch.isalnum())
        if cleaned and cleaned not in deduped_tokens:
            deduped_tokens.append(cleaned)

    tags = [platform_target.casefold(), "trend"]
    for token in deduped_tokens[:5]:
        tags.append(token)
    return tags
