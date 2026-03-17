from pydantic import BaseModel


class GenerationProfile(BaseModel):
    format: str
    platform_target: str
    tone: str
    language: str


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
    model_version: str

