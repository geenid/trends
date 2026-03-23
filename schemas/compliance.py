from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class AssetPlan(BaseModel):
    asset_sources: list[dict[str, Any]] = Field(default_factory=list)
    uses_tts: bool = False
    uses_synthetic_visuals: bool = False
    affiliate_links_present: bool = False
    copyright_safe_assets_confirmed: bool | None = None


class DraftAssetPlanInput(BaseModel):
    draft_id: str = Field(..., min_length=1)
    asset_plan: AssetPlan = Field(default_factory=AssetPlan)


class ComplianceRunRequest(BaseModel):
    generation_run_id: str = Field(..., min_length=1)
    policy_version: str = Field(default="policy_gate_v1", min_length=1, max_length=64)
    check_version: str = Field(default="manual_checks_v1", min_length=1, max_length=64)
    asset_plans: list[DraftAssetPlanInput] = Field(default_factory=list)


class ComplianceDecision(BaseModel):
    decision_id: str
    draft_id: str
    status: Literal["pass", "needs_review", "fail"]
    flags: list[str]
    required_disclosures: list[str]
    required_labels: list[str]
    rationale: dict[str, Any]


class ComplianceRunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    generation_run_id: str
    scoring_run_id: str
    ingest_run_id: str
    status: str
    policy_version: str
    check_version: str
    idempotency_key: str
    started_at: datetime
    finished_at: datetime | None = None
    error_message: str | None = None
    created_at: datetime
    updated_at: datetime


class ComplianceDecisionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    compliance_run_id: str
    draft_pack_id: str
    generation_run_id: str
    ranked_topic_id: str
    scoring_run_id: str
    ingest_run_id: str
    topic_id: str
    status: str
    flags: list[str]
    required_disclosures: list[str]
    required_labels: list[str]
    rationale: dict[str, Any]
    asset_plan: dict[str, Any]
    policy_version: str
    check_version: str
    idempotency_key: str
    created_at: datetime
    updated_at: datetime
