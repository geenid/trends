from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
import json

from core.logging import get_logger
from db.models import ComplianceRunStatus, ContentLifecycleState, ReviewDecisionRecord, ReviewDecisionStatus
from db.repository import Repository
from pipelines.monitoring.service import record_audit_event
from schemas.review import ReviewCandidate, ReviewDecision, ReviewDecisionRequest

logger = get_logger(__name__)


class ReviewError(RuntimeError):
    pass


class InvalidReviewRequestError(ReviewError):
    pass


def list_review_candidates(compliance_run_id: str, repository: Repository) -> list[ReviewCandidate]:
    compliance_run = repository.get_compliance_run(compliance_run_id)
    if compliance_run is None:
        raise InvalidReviewRequestError(f"Unknown compliance run: {compliance_run_id}")
    if compliance_run.status != ComplianceRunStatus.SUCCEEDED.value:
        raise InvalidReviewRequestError(
            f"Compliance run {compliance_run_id} must be succeeded before review."
        )

    candidates: list[ReviewCandidate] = []
    for decision in repository.list_compliance_decisions(compliance_run_id):
        draft_pack = repository.get_draft_pack(decision.draft_pack_id)
        ranked_topic = repository.get_ranked_topic(decision.ranked_topic_id)
        if draft_pack is None or ranked_topic is None:
            raise ReviewError(
                f"Unable to build review candidate for compliance decision {decision.id}."
            )
        latest_decision = repository.get_latest_review_decision(decision.id)
        candidates.append(
            ReviewCandidate(
                topic_signal_ref=ranked_topic.topic_signal_id,
                ranked_topic_ref=decision.ranked_topic_id,
                draft_pack_ref=decision.draft_pack_id,
                compliance_decision_ref=decision.id,
                render_bundle_ref=latest_decision.render_bundle_ref if latest_decision else None,
                compliance_status=decision.status,
                required_disclosures=decision.required_disclosures,
                required_labels=decision.required_labels,
                lifecycle_state=draft_pack.lifecycle_state,
                allowed_actions=allowed_review_actions(decision.status),
                latest_review_status=latest_decision.status if latest_decision else None,
            )
        )
    return candidates


def create_review_decision(
    request: ReviewDecisionRequest,
    repository: Repository,
) -> ReviewDecisionRecord:
    compliance_decision = repository.get_compliance_decision(request.compliance_decision_id)
    if compliance_decision is None:
        raise InvalidReviewRequestError(
            f"Unknown compliance decision: {request.compliance_decision_id}"
        )

    compliance_run = repository.get_compliance_run(compliance_decision.compliance_run_id)
    if compliance_run is None:
        raise ReviewError(
            f"Compliance run {compliance_decision.compliance_run_id} is missing for review."
        )
    if compliance_run.status != ComplianceRunStatus.SUCCEEDED.value:
        raise InvalidReviewRequestError(
            f"Compliance run {compliance_decision.compliance_run_id} must be succeeded before review."
        )

    allowed_actions = allowed_review_actions(compliance_decision.status)
    if request.status not in allowed_actions:
        raise InvalidReviewRequestError(
            f"Review action {request.status} is not allowed for compliance status {compliance_decision.status}."
        )

    idempotency_key = build_review_decision_idempotency_key(request=request)
    existing = repository.get_review_decision_by_idempotency_key(idempotency_key)
    if existing is not None:
        return existing

    latest_decision = repository.get_latest_review_decision(compliance_decision.id)
    if latest_decision is not None and latest_decision.status in {
        ReviewDecisionStatus.APPROVED.value,
        ReviewDecisionStatus.REJECTED.value,
    }:
        raise InvalidReviewRequestError(
            f"Compliance decision {compliance_decision.id} already has terminal review status {latest_decision.status}."
        )

    reviewed_at = datetime.now(timezone.utc)
    decision = ReviewDecision(
        review_id=idempotency_key[:36],
        status=request.status,
        editor_notes=request.editor_notes,
        edited_fields=request.edited_fields,
        reviewer_id=request.reviewer_id,
        reviewed_at=reviewed_at,
        render_bundle_ref=request.render_bundle_ref,
    )
    record = repository.create_review_decision(
        compliance_decision=compliance_decision,
        decision=decision,
        idempotency_key=idempotency_key,
    )

    lifecycle_state_after = None
    if request.status == ReviewDecisionStatus.APPROVED.value:
        draft_pack = repository.set_draft_pack_lifecycle_state(
            compliance_decision.draft_pack_id,
            lifecycle_state=ContentLifecycleState.REVIEWED,
        )
        lifecycle_state_after = draft_pack.lifecycle_state

    record_audit_event(
        repository,
        action="review_decision.recorded",
        subject_id=record.id,
        metadata={
            "compliance_run_id": compliance_decision.compliance_run_id,
            "compliance_decision_id": compliance_decision.id,
            "draft_pack_id": compliance_decision.draft_pack_id,
            "status": request.status,
            "reviewer_id": request.reviewer_id,
            "edited_field_names": sorted(request.edited_fields.keys()),
            "render_bundle_ref": request.render_bundle_ref,
            "lifecycle_state_after": lifecycle_state_after,
            "reviewed_at": reviewed_at.isoformat(),
        },
        actor_id=request.reviewer_id,
    )
    logger.info(
        "review decision recorded review_id=%s compliance_decision_id=%s status=%s",
        record.id,
        compliance_decision.id,
        request.status,
    )
    return record


def allowed_review_actions(
    compliance_status: str,
) -> list[str]:
    if compliance_status == "pass":
        return [
            ReviewDecisionStatus.APPROVED.value,
            ReviewDecisionStatus.REJECTED.value,
            ReviewDecisionStatus.HOLD.value,
        ]
    return [
        ReviewDecisionStatus.REJECTED.value,
        ReviewDecisionStatus.HOLD.value,
    ]


def build_review_decision_idempotency_key(*, request: ReviewDecisionRequest) -> str:
    return sha256(
        (
            f"{request.compliance_decision_id}:{request.reviewer_id}:{request.status}:"
            f"{request.editor_notes or ''}:{request.render_bundle_ref or ''}:"
            f"{json.dumps(request.edited_fields, sort_keys=True, separators=(',', ':'))}"
        ).encode("utf-8")
    ).hexdigest()
