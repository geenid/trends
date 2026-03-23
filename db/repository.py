from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
import json

from sqlalchemy import delete, select, text
from sqlalchemy.orm import Session

from db.models import (
    AuditEvent,
    ComplianceDecisionRecord,
    ComplianceRun,
    ComplianceRunStatus,
    ContentLifecycleState,
    DraftPackRecord,
    GenerationRun,
    GenerationRunStatus,
    IngestRun,
    IngestRunStatus,
    RankedTopic,
    ReviewDecisionRecord,
    ReviewDecisionStatus,
    ScoringRun,
    ScoringRunStatus,
    TopicSignal,
)
from schemas.compliance import ComplianceDecision, ComplianceRunRequest
from schemas.generation import DraftPack, GenerationRunRequest
from schemas.ingest import TopicSignal as TopicSignalSchema
from schemas.review import ReviewDecision
from schemas.scoring import RankedTopic as RankedTopicSchema


class Repository:
    def __init__(self, session: Session):
        self.session = session

    def health(self) -> dict[str, str]:
        self.session.execute(text("SELECT 1"))
        return {"status": "ok"}

    def get_or_create_ingest_run(
        self,
        *,
        source: str,
        geo: str,
        hours: int,
        category_id: int | None,
    ) -> tuple[IngestRun, bool]:
        date_bucket = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        idempotency_key = sha256(
            f"{source}:{geo}:{hours}:{category_id}:{date_bucket}".encode("utf-8")
        ).hexdigest()

        existing = self.session.scalar(
            select(IngestRun).where(IngestRun.idempotency_key == idempotency_key)
        )
        if existing is not None:
            return existing, False

        ingest_run = IngestRun(
            source=source,
            geo=geo,
            hours=hours,
            category_id=category_id,
            status=IngestRunStatus.QUEUED.value,
            idempotency_key=idempotency_key,
        )
        self.session.add(ingest_run)
        self.session.commit()
        self.session.refresh(ingest_run)
        return ingest_run, True

    def get_ingest_run(self, ingest_run_id: str) -> IngestRun | None:
        return self.session.get(IngestRun, ingest_run_id)

    def set_ingest_run_status(
        self,
        ingest_run_id: str,
        *,
        status: IngestRunStatus,
        error_message: str | None = None,
        finished_at: datetime | None = None,
    ) -> IngestRun:
        ingest_run = self.session.get(IngestRun, ingest_run_id)
        if ingest_run is None:
            raise ValueError(f"Unknown ingest run: {ingest_run_id}")

        ingest_run.status = status.value
        ingest_run.error_message = error_message
        if status == IngestRunStatus.RUNNING:
            ingest_run.started_at = datetime.now(timezone.utc)
            ingest_run.finished_at = None
        elif finished_at is not None:
            ingest_run.finished_at = finished_at

        self.session.add(ingest_run)
        self.session.commit()
        self.session.refresh(ingest_run)
        return ingest_run

    def replace_topic_signals(
        self,
        ingest_run_id: str,
        topic_signals: list[TopicSignalSchema],
    ) -> None:
        self.session.execute(delete(TopicSignal).where(TopicSignal.ingest_run_id == ingest_run_id))
        self.session.add_all(
            [
                TopicSignal(
                    ingest_run_id=ingest_run_id,
                    topic_id=signal.topic_id,
                    title=signal.title,
                    geo=signal.geo,
                    hours_window=signal.hours_window,
                    captured_at=signal.captured_at,
                    provider=signal.provider,
                    provider_signal=signal.provider_signal,
                    source_payload_ref=signal.source_payload_ref,
                )
                for signal in topic_signals
            ]
        )
        self.session.commit()

    def count_topic_signals(self, ingest_run_id: str) -> int:
        ingest_run = self.session.get(IngestRun, ingest_run_id)
        if ingest_run is None:
            raise ValueError(f"Unknown ingest run: {ingest_run_id}")
        return len(ingest_run.topic_signals)

    def create_audit_event(
        self,
        *,
        actor_type: str,
        actor_id: str,
        action: str,
        subject_id: str,
        metadata_json: dict,
    ) -> AuditEvent:
        event = AuditEvent(
            actor_type=actor_type,
            actor_id=actor_id,
            action=action,
            subject_id=subject_id,
            metadata_json=metadata_json,
        )
        self.session.add(event)
        self.session.commit()
        self.session.refresh(event)
        return event

    def list_audit_events(self, subject_id: str | None = None) -> list[AuditEvent]:
        statement = select(AuditEvent).order_by(AuditEvent.created_at.asc())
        if subject_id is not None:
            statement = statement.where(AuditEvent.subject_id == subject_id)
        return list(self.session.scalars(statement))

    def list_ingest_runs(self, limit: int = 20) -> list[IngestRun]:
        statement = select(IngestRun).order_by(IngestRun.created_at.desc()).limit(limit)
        return list(self.session.scalars(statement))

    def list_topic_signals_for_ingest_run(self, ingest_run_id: str) -> list[TopicSignal]:
        statement = (
            select(TopicSignal)
            .where(TopicSignal.ingest_run_id == ingest_run_id)
            .order_by(TopicSignal.created_at.asc())
        )
        return list(self.session.scalars(statement))

    def get_or_create_scoring_run(
        self,
        *,
        ingest_run_id: str,
        scoring_version: str,
    ) -> tuple[ScoringRun, bool]:
        idempotency_key = sha256(f"{ingest_run_id}:{scoring_version}".encode("utf-8")).hexdigest()
        existing = self.session.scalar(
            select(ScoringRun).where(ScoringRun.idempotency_key == idempotency_key)
        )
        if existing is not None:
            return existing, False

        scoring_run = ScoringRun(
            ingest_run_id=ingest_run_id,
            status=ScoringRunStatus.QUEUED.value,
            scoring_version=scoring_version,
            idempotency_key=idempotency_key,
        )
        self.session.add(scoring_run)
        self.session.commit()
        self.session.refresh(scoring_run)
        return scoring_run, True

    def get_scoring_run(self, scoring_run_id: str) -> ScoringRun | None:
        return self.session.get(ScoringRun, scoring_run_id)

    def set_scoring_run_status(
        self,
        scoring_run_id: str,
        *,
        status: ScoringRunStatus,
        error_message: str | None = None,
        finished_at: datetime | None = None,
    ) -> ScoringRun:
        scoring_run = self.session.get(ScoringRun, scoring_run_id)
        if scoring_run is None:
            raise ValueError(f"Unknown scoring run: {scoring_run_id}")

        scoring_run.status = status.value
        scoring_run.error_message = error_message
        if status == ScoringRunStatus.RUNNING:
            scoring_run.started_at = datetime.now(timezone.utc)
            scoring_run.finished_at = None
        elif finished_at is not None:
            scoring_run.finished_at = finished_at

        self.session.add(scoring_run)
        self.session.commit()
        self.session.refresh(scoring_run)
        return scoring_run

    def replace_ranked_topics(
        self,
        scoring_run_id: str,
        ranked_topics: list[RankedTopicSchema],
    ) -> None:
        self.session.execute(delete(RankedTopic).where(RankedTopic.scoring_run_id == scoring_run_id))
        self.session.add_all(
            [
                RankedTopic(
                    scoring_run_id=scoring_run_id,
                    topic_signal_id=ranked_topic.topic_signal_id,
                    topic_id=ranked_topic.topic_id,
                    score=ranked_topic.score,
                    score_breakdown=ranked_topic.score_breakdown,
                    novelty_cluster_id=ranked_topic.novelty_cluster_id,
                    risk_level=ranked_topic.risk_level,
                    feasibility=ranked_topic.feasibility,
                    selected_for_generation=ranked_topic.selected_for_generation,
                )
                for ranked_topic in ranked_topics
            ]
        )
        self.session.commit()

    def count_ranked_topics(self, scoring_run_id: str) -> int:
        scoring_run = self.session.get(ScoringRun, scoring_run_id)
        if scoring_run is None:
            raise ValueError(f"Unknown scoring run: {scoring_run_id}")
        return len(scoring_run.ranked_topics)

    def list_scoring_runs(self, limit: int = 20) -> list[ScoringRun]:
        statement = select(ScoringRun).order_by(ScoringRun.created_at.desc()).limit(limit)
        return list(self.session.scalars(statement))

    def list_ranked_topics(self, scoring_run_id: str) -> list[RankedTopic]:
        statement = (
            select(RankedTopic)
            .where(RankedTopic.scoring_run_id == scoring_run_id)
            .order_by(RankedTopic.score.desc(), RankedTopic.created_at.asc())
        )
        return list(self.session.scalars(statement))

    def get_ranked_topic(self, ranked_topic_id: str) -> RankedTopic | None:
        return self.session.get(RankedTopic, ranked_topic_id)

    def get_or_create_generation_run(
        self,
        *,
        request: GenerationRunRequest,
    ) -> tuple[GenerationRun, bool]:
        idempotency_key = sha256(
            (
                f"{request.scoring_run_id}:{request.profile.format}:{request.profile.platform_target}:"
                f"{request.profile.tone}:{request.profile.language}:{request.prompt_version}:"
                f"{request.provider_name}:{request.model_version}"
            ).encode("utf-8")
        ).hexdigest()
        existing = self.session.scalar(
            select(GenerationRun).where(GenerationRun.idempotency_key == idempotency_key)
        )
        if existing is not None:
            return existing, False

        generation_run = GenerationRun(
            scoring_run_id=request.scoring_run_id,
            status=GenerationRunStatus.QUEUED.value,
            generation_format=request.profile.format,
            platform_target=request.profile.platform_target,
            tone=request.profile.tone,
            language=request.profile.language,
            prompt_version=request.prompt_version,
            provider_name=request.provider_name,
            model_version=request.model_version,
            idempotency_key=idempotency_key,
        )
        self.session.add(generation_run)
        self.session.commit()
        self.session.refresh(generation_run)
        return generation_run, True

    def get_generation_run(self, generation_run_id: str) -> GenerationRun | None:
        return self.session.get(GenerationRun, generation_run_id)

    def set_generation_run_status(
        self,
        generation_run_id: str,
        *,
        status: GenerationRunStatus,
        error_message: str | None = None,
        finished_at: datetime | None = None,
    ) -> GenerationRun:
        generation_run = self.session.get(GenerationRun, generation_run_id)
        if generation_run is None:
            raise ValueError(f"Unknown generation run: {generation_run_id}")

        generation_run.status = status.value
        generation_run.error_message = error_message
        if status == GenerationRunStatus.RUNNING:
            generation_run.started_at = datetime.now(timezone.utc)
            generation_run.finished_at = None
        elif finished_at is not None:
            generation_run.finished_at = finished_at

        self.session.add(generation_run)
        self.session.commit()
        self.session.refresh(generation_run)
        return generation_run

    def list_generation_runs(self, limit: int = 20) -> list[GenerationRun]:
        statement = select(GenerationRun).order_by(GenerationRun.created_at.desc()).limit(limit)
        return list(self.session.scalars(statement))

    def list_selected_ranked_topics(self, scoring_run_id: str) -> list[RankedTopic]:
        statement = (
            select(RankedTopic)
            .where(
                RankedTopic.scoring_run_id == scoring_run_id,
                RankedTopic.selected_for_generation.is_(True),
            )
            .order_by(RankedTopic.score.desc(), RankedTopic.created_at.asc())
        )
        return list(self.session.scalars(statement))

    def get_draft_pack_by_idempotency_key(self, idempotency_key: str) -> DraftPackRecord | None:
        return self.session.scalar(
            select(DraftPackRecord).where(DraftPackRecord.idempotency_key == idempotency_key)
        )

    def create_draft_pack(
        self,
        *,
        generation_run_id: str,
        ranked_topic_id: str,
        scoring_run_id: str,
        ingest_run_id: str,
        draft_pack: DraftPack,
        idempotency_key: str,
        generation_request: GenerationRunRequest,
    ) -> DraftPackRecord:
        record = DraftPackRecord(
            id=draft_pack.draft_id,
            generation_run_id=generation_run_id,
            ranked_topic_id=ranked_topic_id,
            scoring_run_id=scoring_run_id,
            ingest_run_id=ingest_run_id,
            topic_id=draft_pack.topic_id,
            lifecycle_state=ContentLifecycleState.DRAFTED.value,
            generation_format=generation_request.profile.format,
            platform_target=generation_request.profile.platform_target,
            tone=generation_request.profile.tone,
            language=generation_request.profile.language,
            hook=draft_pack.hook,
            outline=draft_pack.outline,
            script=draft_pack.script,
            titles=draft_pack.titles,
            captions=draft_pack.captions,
            tags=draft_pack.tags,
            cta=draft_pack.cta,
            compliance_hints=draft_pack.compliance_hints,
            prompt_version=draft_pack.prompt_version,
            provider_name=draft_pack.provider_name,
            model_version=draft_pack.model_version,
            idempotency_key=idempotency_key,
        )
        self.session.add(record)
        self.session.commit()
        self.session.refresh(record)
        return record

    def count_draft_packs(self, generation_run_id: str) -> int:
        generation_run = self.session.get(GenerationRun, generation_run_id)
        if generation_run is None:
            raise ValueError(f"Unknown generation run: {generation_run_id}")
        return len(generation_run.draft_packs)

    def list_draft_packs(self, generation_run_id: str) -> list[DraftPackRecord]:
        statement = (
            select(DraftPackRecord)
            .where(DraftPackRecord.generation_run_id == generation_run_id)
            .order_by(DraftPackRecord.created_at.asc())
        )
        return list(self.session.scalars(statement))

    def get_draft_pack(self, draft_pack_id: str) -> DraftPackRecord | None:
        return self.session.get(DraftPackRecord, draft_pack_id)

    def set_draft_pack_lifecycle_state(
        self,
        draft_pack_id: str,
        *,
        lifecycle_state: ContentLifecycleState,
    ) -> DraftPackRecord:
        draft_pack = self.session.get(DraftPackRecord, draft_pack_id)
        if draft_pack is None:
            raise ValueError(f"Unknown draft pack: {draft_pack_id}")

        draft_pack.lifecycle_state = lifecycle_state.value
        self.session.add(draft_pack)
        self.session.commit()
        self.session.refresh(draft_pack)
        return draft_pack

    def get_or_create_compliance_run(
        self,
        *,
        request: ComplianceRunRequest,
        scoring_run_id: str,
        ingest_run_id: str,
    ) -> tuple[ComplianceRun, bool]:
        normalized_asset_plans = [
            {
                "draft_id": item.draft_id,
                "asset_plan": item.asset_plan.model_dump(mode="json"),
            }
            for item in sorted(request.asset_plans, key=lambda item: item.draft_id)
        ]
        idempotency_key = sha256(
            (
                f"{request.generation_run_id}:{request.policy_version}:{request.check_version}:"
                f"{json.dumps(normalized_asset_plans, sort_keys=True, separators=(',', ':'))}"
            ).encode("utf-8")
        ).hexdigest()
        existing = self.session.scalar(
            select(ComplianceRun).where(ComplianceRun.idempotency_key == idempotency_key)
        )
        if existing is not None:
            return existing, False

        compliance_run = ComplianceRun(
            generation_run_id=request.generation_run_id,
            scoring_run_id=scoring_run_id,
            ingest_run_id=ingest_run_id,
            status=ComplianceRunStatus.QUEUED.value,
            policy_version=request.policy_version,
            check_version=request.check_version,
            idempotency_key=idempotency_key,
        )
        self.session.add(compliance_run)
        self.session.commit()
        self.session.refresh(compliance_run)
        return compliance_run, True

    def get_compliance_run(self, compliance_run_id: str) -> ComplianceRun | None:
        return self.session.get(ComplianceRun, compliance_run_id)

    def set_compliance_run_status(
        self,
        compliance_run_id: str,
        *,
        status: ComplianceRunStatus,
        error_message: str | None = None,
        finished_at: datetime | None = None,
    ) -> ComplianceRun:
        compliance_run = self.session.get(ComplianceRun, compliance_run_id)
        if compliance_run is None:
            raise ValueError(f"Unknown compliance run: {compliance_run_id}")

        compliance_run.status = status.value
        compliance_run.error_message = error_message
        if status == ComplianceRunStatus.RUNNING:
            compliance_run.started_at = datetime.now(timezone.utc)
            compliance_run.finished_at = None
        elif finished_at is not None:
            compliance_run.finished_at = finished_at

        self.session.add(compliance_run)
        self.session.commit()
        self.session.refresh(compliance_run)
        return compliance_run

    def list_compliance_runs(self, limit: int = 20) -> list[ComplianceRun]:
        statement = select(ComplianceRun).order_by(ComplianceRun.created_at.desc()).limit(limit)
        return list(self.session.scalars(statement))

    def get_compliance_decision_by_idempotency_key(
        self,
        idempotency_key: str,
    ) -> ComplianceDecisionRecord | None:
        return self.session.scalar(
            select(ComplianceDecisionRecord).where(
                ComplianceDecisionRecord.idempotency_key == idempotency_key
            )
        )

    def get_compliance_decision(self, compliance_decision_id: str) -> ComplianceDecisionRecord | None:
        return self.session.get(ComplianceDecisionRecord, compliance_decision_id)

    def create_compliance_decision(
        self,
        *,
        compliance_run_id: str,
        draft_pack: DraftPackRecord,
        decision: ComplianceDecision,
        asset_plan: dict,
        policy_version: str,
        check_version: str,
        idempotency_key: str,
    ) -> ComplianceDecisionRecord:
        record = ComplianceDecisionRecord(
            id=decision.decision_id,
            compliance_run_id=compliance_run_id,
            draft_pack_id=draft_pack.id,
            generation_run_id=draft_pack.generation_run_id,
            ranked_topic_id=draft_pack.ranked_topic_id,
            scoring_run_id=draft_pack.scoring_run_id,
            ingest_run_id=draft_pack.ingest_run_id,
            topic_id=draft_pack.topic_id,
            status=decision.status,
            flags=decision.flags,
            required_disclosures=decision.required_disclosures,
            required_labels=decision.required_labels,
            rationale=decision.rationale,
            asset_plan=asset_plan,
            policy_version=policy_version,
            check_version=check_version,
            idempotency_key=idempotency_key,
        )
        self.session.add(record)
        self.session.commit()
        self.session.refresh(record)
        return record

    def count_compliance_decisions(self, compliance_run_id: str) -> int:
        compliance_run = self.session.get(ComplianceRun, compliance_run_id)
        if compliance_run is None:
            raise ValueError(f"Unknown compliance run: {compliance_run_id}")
        return len(compliance_run.decisions)

    def list_compliance_decisions(self, compliance_run_id: str) -> list[ComplianceDecisionRecord]:
        statement = (
            select(ComplianceDecisionRecord)
            .where(ComplianceDecisionRecord.compliance_run_id == compliance_run_id)
            .order_by(ComplianceDecisionRecord.created_at.asc())
        )
        return list(self.session.scalars(statement))

    def get_review_decision_by_idempotency_key(
        self,
        idempotency_key: str,
    ) -> ReviewDecisionRecord | None:
        return self.session.scalar(
            select(ReviewDecisionRecord).where(ReviewDecisionRecord.idempotency_key == idempotency_key)
        )

    def list_review_decisions(self, limit: int = 20) -> list[ReviewDecisionRecord]:
        statement = select(ReviewDecisionRecord).order_by(ReviewDecisionRecord.reviewed_at.desc()).limit(
            limit
        )
        return list(self.session.scalars(statement))

    def list_review_decisions_for_compliance_decision(
        self,
        compliance_decision_id: str,
    ) -> list[ReviewDecisionRecord]:
        statement = (
            select(ReviewDecisionRecord)
            .where(ReviewDecisionRecord.compliance_decision_id == compliance_decision_id)
            .order_by(ReviewDecisionRecord.reviewed_at.asc(), ReviewDecisionRecord.created_at.asc())
        )
        return list(self.session.scalars(statement))

    def create_review_decision(
        self,
        *,
        compliance_decision: ComplianceDecisionRecord,
        decision: ReviewDecision,
        idempotency_key: str,
    ) -> ReviewDecisionRecord:
        record = ReviewDecisionRecord(
            id=decision.review_id,
            compliance_run_id=compliance_decision.compliance_run_id,
            compliance_decision_id=compliance_decision.id,
            draft_pack_id=compliance_decision.draft_pack_id,
            generation_run_id=compliance_decision.generation_run_id,
            ranked_topic_id=compliance_decision.ranked_topic_id,
            scoring_run_id=compliance_decision.scoring_run_id,
            ingest_run_id=compliance_decision.ingest_run_id,
            topic_id=compliance_decision.topic_id,
            reviewer_id=decision.reviewer_id,
            status=decision.status,
            editor_notes=decision.editor_notes,
            edited_fields=decision.edited_fields,
            render_bundle_ref=decision.render_bundle_ref,
            reviewed_at=decision.reviewed_at,
            idempotency_key=idempotency_key,
        )
        self.session.add(record)
        self.session.commit()
        self.session.refresh(record)
        return record

    def get_latest_review_decision(
        self,
        compliance_decision_id: str,
    ) -> ReviewDecisionRecord | None:
        decisions = self.list_review_decisions_for_compliance_decision(compliance_decision_id)
        if not decisions:
            return None
        return decisions[-1]

    def is_terminal_review_status(self, status: str) -> bool:
        return status in {
            ReviewDecisionStatus.APPROVED.value,
            ReviewDecisionStatus.REJECTED.value,
        }
