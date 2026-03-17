from datetime import datetime

from pydantic import BaseModel


class ApprovedContent(BaseModel):
    review_id: str
    draft_id: str
    render_bundle_ref: str
    title: str
    description: str
    tags: list[str]
    disclosure_flags: list[str]
    label_flags: list[str]


class PublishRequest(BaseModel):
    channel_id: str
    privacy_status: str
    schedule_at: datetime | None = None


class PublishResult(BaseModel):
    publish_id: str
    platform: str
    remote_id: str | None = None
    status: str
    privacy_status: str
    quota_cost_estimate: int | None = None
    provider_response_ref: str | None = None

