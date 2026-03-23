from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class ReviewCandidate(BaseModel):
    topic_signal_ref: str
    ranked_topic_ref: str
    draft_pack_ref: str
    compliance_decision_ref: str
    render_bundle_ref: str | None = None
    compliance_status: Literal["pass", "needs_review", "fail"]
    required_disclosures: list[str] = Field(default_factory=list)
    required_labels: list[str] = Field(default_factory=list)
    lifecycle_state: str
    allowed_actions: list[Literal["approved", "rejected", "hold"]] = Field(default_factory=list)
    latest_review_status: Literal["approved", "rejected", "hold"] | None = None


class ReviewDecisionRequest(BaseModel):
    compliance_decision_id: str = Field(..., min_length=1)
    reviewer_id: str = Field(..., min_length=1, max_length=128)
    status: Literal["approved", "rejected", "hold"]
    editor_notes: str | None = None
    edited_fields: dict[str, Any] = Field(default_factory=dict)
    render_bundle_ref: str | None = None


class ReviewDecision(BaseModel):
    review_id: str
    status: Literal["approved", "rejected", "hold"]
    editor_notes: str | None = None
    edited_fields: dict[str, Any]
    reviewer_id: str
    reviewed_at: datetime
    render_bundle_ref: str | None = None


class ReviewDecisionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    compliance_run_id: str
    compliance_decision_id: str
    draft_pack_id: str
    generation_run_id: str
    ranked_topic_id: str
    scoring_run_id: str
    ingest_run_id: str
    topic_id: str
    reviewer_id: str
    status: str
    editor_notes: str | None = None
    edited_fields: dict[str, Any]
    render_bundle_ref: str | None = None
    reviewed_at: datetime
    idempotency_key: str
    created_at: datetime
    updated_at: datetime
