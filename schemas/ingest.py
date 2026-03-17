from datetime import datetime

from pydantic import BaseModel, ConfigDict


class IngestRunRequest(BaseModel):
    geo: str
    hours: int
    category_id: int | None = None
    source: str = "serpapi_trending_now"


class IngestRunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    source: str
    geo: str
    hours: int
    category_id: int | None = None
    status: str
    idempotency_key: str
    started_at: datetime
    finished_at: datetime | None = None
    error_message: str | None = None
    created_at: datetime
    updated_at: datetime


class TopicSignal(BaseModel):
    topic_id: str
    title: str
    geo: str
    hours_window: int
    captured_at: datetime
    provider: str
    provider_signal: dict
    source_payload_ref: str
