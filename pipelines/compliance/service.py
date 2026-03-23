from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
from hashlib import sha256
import json
from time import perf_counter

from core.logging import get_logger
from db.models import ComplianceRun, ComplianceRunStatus, DraftPackRecord, GenerationRunStatus
from db.repository import Repository
from pipelines.monitoring.service import record_audit_event
from schemas.compliance import AssetPlan, ComplianceDecision, ComplianceRunRequest

logger = get_logger(__name__)


class ComplianceError(RuntimeError):
    pass


class InvalidComplianceRequestError(ComplianceError):
    pass


def run_compliance(request: ComplianceRunRequest, repository: Repository) -> ComplianceRun:
    generation_run = repository.get_generation_run(request.generation_run_id)
    if generation_run is None:
        raise InvalidComplianceRequestError(f"Unknown generation run: {request.generation_run_id}")
    if generation_run.status != GenerationRunStatus.SUCCEEDED.value:
        raise InvalidComplianceRequestError(
            f"Generation run {request.generation_run_id} must be succeeded before compliance."
        )

    draft_packs = repository.list_draft_packs(request.generation_run_id)
    if not draft_packs:
        raise InvalidComplianceRequestError(
            f"Generation run {request.generation_run_id} has no persisted draft packs for compliance."
        )

    known_draft_ids = {draft_pack.id for draft_pack in draft_packs}
    provided_draft_ids = [item.draft_id for item in request.asset_plans]
    duplicate_draft_ids = sorted(
        draft_id for draft_id, count in Counter(provided_draft_ids).items() if count > 1
    )
    if duplicate_draft_ids:
        raise InvalidComplianceRequestError(
            f"Asset plans must be unique per draft id: {', '.join(duplicate_draft_ids)}"
        )

    unknown_draft_ids = sorted(
        {item.draft_id for item in request.asset_plans if item.draft_id not in known_draft_ids}
    )
    if unknown_draft_ids:
        raise InvalidComplianceRequestError(
            f"Asset plans reference unknown draft ids: {', '.join(unknown_draft_ids)}"
        )

    compliance_run, created = repository.get_or_create_compliance_run(
        request=request,
        scoring_run_id=generation_run.scoring_run_id,
        ingest_run_id=draft_packs[0].ingest_run_id,
    )
    if compliance_run.status == ComplianceRunStatus.SUCCEEDED.value and (
        repository.count_compliance_decisions(compliance_run.id) == len(draft_packs)
    ):
        logger.info(
            "compliance request reused existing succeeded run compliance_run_id=%s",
            compliance_run.id,
        )
        return compliance_run

    if compliance_run.status == ComplianceRunStatus.RUNNING.value:
        logger.info("compliance run already running compliance_run_id=%s", compliance_run.id)
        return compliance_run

    if created:
        record_audit_event(
            repository,
            action="compliance_run.created",
            subject_id=compliance_run.id,
            metadata={
                "generation_run_id": request.generation_run_id,
                "scoring_run_id": generation_run.scoring_run_id,
                "ingest_run_id": draft_packs[0].ingest_run_id,
                "policy_version": request.policy_version,
                "check_version": request.check_version,
                "draft_count": len(draft_packs),
            },
            actor_id="api",
        )

    repository.set_compliance_run_status(
        compliance_run.id,
        status=ComplianceRunStatus.RUNNING,
        error_message=None,
    )
    started_at = datetime.now(timezone.utc)
    record_audit_event(
        repository,
        action="compliance_run.started",
        subject_id=compliance_run.id,
        metadata={
            "generation_run_id": request.generation_run_id,
            "scoring_run_id": generation_run.scoring_run_id,
            "ingest_run_id": draft_packs[0].ingest_run_id,
            "policy_version": request.policy_version,
            "check_version": request.check_version,
            "draft_count": len(draft_packs),
            "attempt_started_at": started_at.isoformat(),
        },
        actor_id="compliance_service",
    )

    asset_plan_by_draft = {item.draft_id: item.asset_plan for item in request.asset_plans}
    timer_start = perf_counter()
    try:
        decision_count = 0
        for draft_pack in draft_packs:
            asset_plan = asset_plan_by_draft.get(draft_pack.id, AssetPlan())
            idempotency_key = build_compliance_decision_idempotency_key(
                draft_id=draft_pack.id,
                asset_plan=asset_plan,
                policy_version=request.policy_version,
                check_version=request.check_version,
            )
            existing_decision = repository.get_compliance_decision_by_idempotency_key(idempotency_key)
            if existing_decision is None:
                decision = evaluate_draft_pack(
                    draft_pack=draft_pack,
                    asset_plan=asset_plan,
                    policy_version=request.policy_version,
                    check_version=request.check_version,
                )
                repository.create_compliance_decision(
                    compliance_run_id=compliance_run.id,
                    draft_pack=draft_pack,
                    decision=decision,
                    asset_plan=asset_plan.model_dump(mode="json"),
                    policy_version=request.policy_version,
                    check_version=request.check_version,
                    idempotency_key=idempotency_key,
                )
            decision_count += 1

        finished_at = datetime.now(timezone.utc)
        repository.set_compliance_run_status(
            compliance_run.id,
            status=ComplianceRunStatus.SUCCEEDED,
            error_message=None,
            finished_at=finished_at,
        )
        record_audit_event(
            repository,
            action="compliance_run.completed",
            subject_id=compliance_run.id,
            metadata={
                "generation_run_id": request.generation_run_id,
                "scoring_run_id": generation_run.scoring_run_id,
                "ingest_run_id": draft_packs[0].ingest_run_id,
                "policy_version": request.policy_version,
                "check_version": request.check_version,
                "decision_count": decision_count,
                "latency_ms": round((perf_counter() - timer_start) * 1000, 2),
                "finished_at": finished_at.isoformat(),
            },
            actor_id="compliance_service",
        )
    except Exception as exc:
        finished_at = datetime.now(timezone.utc)
        repository.set_compliance_run_status(
            compliance_run.id,
            status=ComplianceRunStatus.FAILED,
            error_message=str(exc),
            finished_at=finished_at,
        )
        record_audit_event(
            repository,
            action="compliance_run.failed",
            subject_id=compliance_run.id,
            metadata={
                "generation_run_id": request.generation_run_id,
                "scoring_run_id": generation_run.scoring_run_id,
                "ingest_run_id": draft_packs[0].ingest_run_id,
                "policy_version": request.policy_version,
                "check_version": request.check_version,
                "error": str(exc),
                "finished_at": finished_at.isoformat(),
            },
            actor_id="compliance_service",
        )
        logger.exception("compliance run failed compliance_run_id=%s", compliance_run.id)
        raise

    refreshed_run = repository.get_compliance_run(compliance_run.id)
    if refreshed_run is None:
        raise ComplianceError(f"Unable to reload compliance run {compliance_run.id}")
    return refreshed_run


def evaluate_draft_pack(
    *,
    draft_pack: DraftPackRecord,
    asset_plan: AssetPlan,
    policy_version: str,
    check_version: str,
) -> ComplianceDecision:
    flags: list[str] = []
    required_disclosures: list[str] = []
    required_labels: list[str] = []
    reasons: list[str] = []
    check_results: dict[str, dict[str, object]] = {}
    overall_status = "pass"

    if asset_plan.copyright_safe_assets_confirmed is True:
        check_results["copyright"] = {
            "status": "pass",
            "reason": "Asset provenance was manually confirmed as owned, licensed, or otherwise permitted.",
        }
    elif asset_plan.copyright_safe_assets_confirmed is False:
        flags.append("copyright_assets_not_safe")
        reasons.append("Manual asset review marked one or more assets as not copyright-safe.")
        check_results["copyright"] = {
            "status": "fail",
            "reason": reasons[-1],
        }
        overall_status = "fail"
    else:
        flags.append("copyright_manual_review_required")
        reasons.append("Asset provenance has not been manually verified yet.")
        check_results["copyright"] = {
            "status": "needs_review",
            "reason": reasons[-1],
        }
        overall_status = "needs_review"

    disclosure_hint_present = bool(
        str(draft_pack.compliance_hints.get("disclosure_hint", "")).strip()
    )
    if asset_plan.affiliate_links_present:
        required_disclosures.append("affiliate_or_sponsored_disclosure")
        if disclosure_hint_present:
            check_results["ads_disclosure"] = {
                "status": "pass",
                "reason": "The draft pack includes a disclosure hint for affiliate or sponsored context.",
            }
        else:
            flags.append("missing_disclosure_hint")
            reasons.append("Affiliate or sponsored context is present but the draft pack is missing a disclosure hint.")
            check_results["ads_disclosure"] = {
                "status": "needs_review",
                "reason": reasons[-1],
            }
            if overall_status != "fail":
                overall_status = "needs_review"
    else:
        check_results["ads_disclosure"] = {
            "status": "pass",
            "reason": "No affiliate or sponsored context was declared for this draft pack.",
        }

    youtube_label_required = draft_pack.platform_target.casefold() == "youtube" and (
        asset_plan.uses_synthetic_visuals
        or bool(draft_pack.compliance_hints.get("altered_content_check"))
    )
    if youtube_label_required:
        required_labels.append("youtube_altered_or_synthetic_content")
        flags.append("youtube_label_required")
        check_results["aigc_labeling"] = {
            "status": "pass",
            "reason": "YouTube-targeted draft requires altered or synthetic content labeling to be carried forward.",
        }
    else:
        check_results["aigc_labeling"] = {
            "status": "pass",
            "reason": "No YouTube altered-content labeling requirement was detected for this draft pack.",
        }

    rationale = {
        "reasons": reasons,
        "checks": check_results,
        "policy_version": policy_version,
        "check_version": check_version,
    }
    decision_id = sha256(
        (
            f"{draft_pack.id}:{policy_version}:{check_version}:"
            f"{json.dumps(asset_plan.model_dump(mode='json'), sort_keys=True, separators=(',', ':'))}"
        ).encode("utf-8")
    ).hexdigest()[:36]
    return ComplianceDecision(
        decision_id=decision_id,
        draft_id=draft_pack.id,
        status=overall_status,
        flags=flags,
        required_disclosures=required_disclosures,
        required_labels=required_labels,
        rationale=rationale,
    )


def build_compliance_decision_idempotency_key(
    *,
    draft_id: str,
    asset_plan: AssetPlan,
    policy_version: str,
    check_version: str,
) -> str:
    return sha256(
        (
            f"{draft_id}:{policy_version}:{check_version}:"
            f"{json.dumps(asset_plan.model_dump(mode='json'), sort_keys=True, separators=(',', ':'))}"
        ).encode("utf-8")
    ).hexdigest()
