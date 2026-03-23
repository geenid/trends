from pipelines.review.service import allowed_review_actions, build_review_decision_idempotency_key
from schemas.review import ReviewDecisionRequest


def test_allowed_review_actions_are_strict_for_non_pass_compliance() -> None:
    assert allowed_review_actions("pass") == ["approved", "rejected", "hold"]
    assert allowed_review_actions("needs_review") == ["rejected", "hold"]
    assert allowed_review_actions("fail") == ["rejected", "hold"]


def test_review_decision_idempotency_key_is_stable() -> None:
    request = ReviewDecisionRequest(
        compliance_decision_id="compliance-decision-1",
        reviewer_id="reviewer-1",
        status="approved",
        editor_notes="Tightened the title.",
        edited_fields={"titles": ["Revised title"]},
        render_bundle_ref=None,
    )

    first_key = build_review_decision_idempotency_key(request=request)
    second_key = build_review_decision_idempotency_key(request=request)

    assert first_key == second_key
    assert len(first_key) == 64
