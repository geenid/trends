from datetime import datetime

from pydantic import BaseModel


class ReviewCandidate(BaseModel):
    topic_signal_ref: str
    ranked_topic_ref: str
    draft_pack_ref: str
    compliance_decision_ref: str
    render_bundle_ref: str | None = None


class ReviewDecision(BaseModel):
    review_id: str
    status: str
    editor_notes: str | None = None
    edited_fields: dict
    reviewer_id: str
    reviewed_at: datetime

