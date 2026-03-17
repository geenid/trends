from datetime import datetime

from pydantic import BaseModel


class PipelineEvent(BaseModel):
    event_type: str
    content_item_id: str | None = None
    stage: str
    status: str
    payload_ref: str | None = None
    occurred_at: datetime


class AuditRecord(BaseModel):
    actor_type: str
    actor_id: str
    action: str
    subject_id: str
    metadata: dict

