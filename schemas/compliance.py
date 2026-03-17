from pydantic import BaseModel


class AssetPlan(BaseModel):
    asset_sources: list[dict]
    uses_tts: bool
    uses_synthetic_visuals: bool
    affiliate_links_present: bool


class ComplianceDecision(BaseModel):
    decision_id: str
    draft_id: str
    status: str
    flags: list[str]
    required_disclosures: list[str]
    required_labels: list[str]
    rationale: dict

