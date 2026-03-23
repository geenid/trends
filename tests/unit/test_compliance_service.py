from datetime import datetime, timezone

from db.models import DraftPackRecord
from pipelines.compliance.service import (
    build_compliance_decision_idempotency_key,
    evaluate_draft_pack,
)
from schemas.compliance import AssetPlan


def make_draft_pack(*, draft_id: str, platform_target: str = "youtube") -> DraftPackRecord:
    now = datetime.now(timezone.utc)
    return DraftPackRecord(
        id=draft_id,
        generation_run_id="generation-run-1",
        ranked_topic_id="ranked-topic-1",
        scoring_run_id="scoring-run-1",
        ingest_run_id="ingest-run-1",
        topic_id="topic-1",
        lifecycle_state="DRAFTED",
        generation_format="short",
        platform_target=platform_target,
        tone="informative",
        language="en",
        hook="Hook",
        outline=["One", "Two"],
        script="Script",
        titles=["Title"],
        captions=["Caption"],
        tags=["youtube", "trend"],
        cta="Review",
        compliance_hints={
            "disclosure_hint": "Add sponsor or affiliate disclosure only if a commercial relationship exists.",
            "altered_content_check": platform_target == "youtube",
        },
        prompt_version="draft_pack_v1",
        provider_name="internal_template",
        model_version="template_v1",
        idempotency_key=f"idempotency-{draft_id}",
        created_at=now,
        updated_at=now,
    )


def test_evaluate_draft_pack_returns_pass_when_manual_checks_are_satisfied() -> None:
    decision = evaluate_draft_pack(
        draft_pack=make_draft_pack(draft_id="draft-pass"),
        asset_plan=AssetPlan(
            copyright_safe_assets_confirmed=True,
            affiliate_links_present=True,
            uses_synthetic_visuals=True,
        ),
        policy_version="policy_gate_v1",
        check_version="manual_checks_v1",
    )

    assert decision.status == "pass"
    assert "affiliate_or_sponsored_disclosure" in decision.required_disclosures
    assert "youtube_altered_or_synthetic_content" in decision.required_labels
    assert "youtube_label_required" in decision.flags


def test_evaluate_draft_pack_requires_review_when_manual_asset_check_is_pending() -> None:
    decision = evaluate_draft_pack(
        draft_pack=make_draft_pack(draft_id="draft-review"),
        asset_plan=AssetPlan(),
        policy_version="policy_gate_v1",
        check_version="manual_checks_v1",
    )

    assert decision.status == "needs_review"
    assert "copyright_manual_review_required" in decision.flags
    assert decision.rationale["checks"]["copyright"]["status"] == "needs_review"


def test_evaluate_draft_pack_fails_when_assets_are_not_safe() -> None:
    decision = evaluate_draft_pack(
        draft_pack=make_draft_pack(draft_id="draft-fail"),
        asset_plan=AssetPlan(copyright_safe_assets_confirmed=False),
        policy_version="policy_gate_v1",
        check_version="manual_checks_v1",
    )

    assert decision.status == "fail"
    assert "copyright_assets_not_safe" in decision.flags
    assert decision.rationale["checks"]["copyright"]["status"] == "fail"


def test_compliance_decision_idempotency_key_is_stable() -> None:
    asset_plan = AssetPlan(
        asset_sources=[{"kind": "stock"}],
        uses_tts=True,
        affiliate_links_present=False,
        copyright_safe_assets_confirmed=True,
    )

    first_key = build_compliance_decision_idempotency_key(
        draft_id="draft-1",
        asset_plan=asset_plan,
        policy_version="policy_gate_v1",
        check_version="manual_checks_v1",
    )
    second_key = build_compliance_decision_idempotency_key(
        draft_id="draft-1",
        asset_plan=asset_plan,
        policy_version="policy_gate_v1",
        check_version="manual_checks_v1",
    )

    assert first_key == second_key
    assert len(first_key) == 64
