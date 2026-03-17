from pydantic import BaseModel


class RenderProfile(BaseModel):
    aspect_ratio: str
    duration_target_sec: int
    template_id: str


class RenderBundle(BaseModel):
    bundle_id: str
    draft_id: str
    audio_asset_refs: list[str]
    visual_asset_refs: list[str]
    caption_asset_ref: str | None = None
    thumbnail_asset_ref: str | None = None
    render_manifest_ref: str
    cost_breakdown: dict

