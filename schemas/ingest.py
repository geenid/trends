from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class IngestRunRequest(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "geo": "NL",
                    "hours": 24,
                    "source": "serpapi_trending_now",
                }
            ]
        }
    )

    geo: str = Field(
        ...,
        min_length=2,
        max_length=2,
        pattern=r"^[A-Z]{2}$",
        description="Two-letter uppercase geo code supported by SerpApi, for example NL or US.",
    )
    hours: Literal[4, 24, 48, 168] = Field(
        ...,
        description="Trending window supported by SerpApi Trending Now.",
    )
    category_id: int | None = Field(
        default=None,
        gt=0,
        description="Optional positive SerpApi category id. Omit the field unless you have a valid category id.",
    )
    source: Literal["serpapi_trending_now"] = "serpapi_trending_now"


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
