from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class GenerationProfile(BaseModel):
    format: Literal["short", "long"] = "short"
    platform_target: str = Field(default="youtube", min_length=1, max_length=64)
    tone: str = Field(default="informative", min_length=1, max_length=64)
    language: str = Field(default="en", min_length=2, max_length=16)


class GenerationRunRequest(BaseModel):
    scoring_run_id: str = Field(..., min_length=1)
    profile: GenerationProfile = Field(default_factory=GenerationProfile)
    prompt_version: str = Field(default="draft_pack_v1", min_length=1, max_length=64)
    provider_name: str = Field(default="internal_template", min_length=1, max_length=64)
    model_version: str = Field(default="template_v1", min_length=1, max_length=64)


class GenerationRunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    scoring_run_id: str
    status: str
    generation_format: str
    platform_target: str
    tone: str
    language: str
    prompt_version: str
    provider_name: str
    model_version: str
    idempotency_key: str
    started_at: datetime
    finished_at: datetime | None = None
    error_message: str | None = None
    created_at: datetime
    updated_at: datetime


class DraftPack(BaseModel):
    draft_id: str
    topic_id: str
    hook: str
    outline: list[str]
    script: str
    titles: list[str]
    captions: list[str]
    tags: list[str]
    cta: str
    compliance_hints: dict
    prompt_version: str
    provider_name: str
    model_version: str


class DraftPackResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    generation_run_id: str
    ranked_topic_id: str
    scoring_run_id: str
    ingest_run_id: str
    topic_id: str
    lifecycle_state: str
    generation_format: str
    platform_target: str
    tone: str
    language: str
    hook: str
    outline: list[str]
    script: str
    titles: list[str]
    captions: list[str]
    tags: list[str]
    cta: str
    compliance_hints: dict
    prompt_version: str
    provider_name: str
    model_version: str
    idempotency_key: str
    created_at: datetime
    updated_at: datetime
