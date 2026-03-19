from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ScoringRunRequest(BaseModel):
    ingest_run_id: str = Field(..., min_length=1)
    scoring_version: str = Field(default="heuristic_v1", min_length=1, max_length=64)


class ScoringRunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    ingest_run_id: str
    status: str
    scoring_version: str
    idempotency_key: str
    started_at: datetime
    finished_at: datetime | None = None
    error_message: str | None = None
    created_at: datetime
    updated_at: datetime


class RankedTopic(BaseModel):
    topic_signal_id: str
    topic_id: str
    score: float
    score_breakdown: dict
    novelty_cluster_id: str
    risk_level: Literal["low", "medium", "high"]
    feasibility: Literal["low", "medium", "high"]
    selected_for_generation: bool


class RankedTopicResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    scoring_run_id: str
    topic_signal_id: str
    topic_id: str
    score: float
    score_breakdown: dict
    novelty_cluster_id: str
    risk_level: str
    feasibility: str
    selected_for_generation: bool
    created_at: datetime
    updated_at: datetime
