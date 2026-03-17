# FSD: `media-assembly.render-bundle`

## Summary

Build a render bundle from approved draft content using templates, TTS, captions, thumbnails, and asset references.

## Module

```yaml
module: media-assembly.render-bundle
owner: TBD
goal: "Assemble deterministic media assets that support human review and later publishing without re-running expensive generation steps."
scope:
  in:
    - TTS generation
    - caption generation/export
    - thumbnail generation or selection
    - template-based render manifests
    - asset persistence and cost attribution
  out:
    - final platform upload
    - creative strategy decisions
interfaces:
  inputs:
    - name: DraftPack
      schema: "See generation DraftPack output"
    - name: ComplianceDecision
      schema:
        status: "str"
        required_disclosures: "list[str]"
        required_labels: "list[str]"
    - name: RenderProfile
      schema:
        aspect_ratio: "str"
        duration_target_sec: "int"
        template_id: "str"
  outputs:
    - name: RenderBundle
      schema:
        bundle_id: "str"
        draft_id: "str"
        audio_asset_refs: "list[str]"
        visual_asset_refs: "list[str]"
        caption_asset_ref: "str|null"
        thumbnail_asset_ref: "str|null"
        render_manifest_ref: "str"
        cost_breakdown: "dict"
dependencies:
  internal:
    - object storage
    - template library
    - audit logging
  external_apis:
    - provider: tts_provider
      auth: api_key
      rate_limits: "provider specific"
      docs_ref: "docs/references/Geautomatiseerd verdienen met trendanalyse en AI-contentproductie voor socials.md"
idempotency:
  key: "sha256(draft_id+render_profile+template_version+compliance_decision_id)"
  behavior_on_retry: "Retries reuse existing generated assets where possible and do not create duplicate storage objects unnecessarily."
security:
  secrets: "Provider keys stored in env or secret manager."
  data_classification: "internal"
  logging_redaction: "No secret or signed URL leakage in logs."
  token_storage: "N/A"
compliance_checks:
  - name: approved_asset_sources_only
    rule: "Only asset sources cleared by compliance may be used in the bundle."
error_handling:
  retries: "Retry transient render/TTS failures with bounded backoff."
  fallbacks: "Allow partial bundle failure status; do not mark as review-ready until required assets exist."
  alerting: "Alert on provider failures, storage failures, or abnormal render cost."
metrics:
  - name: render_bundle_success_total
    type: counter
    target: "> 95% after template stabilization"
  - name: render_cost_estimate
    type: histogram
    target: "monitor spend ceilings"
  - name: render_latency_ms
    type: histogram
    target: "template dependent"
tests:
  unit: "manifest generation, idempotent asset naming, cost attribution"
  integration: "storage plus TTS provider mocks"
  e2e: "DraftPack to RenderBundle with persisted asset references"
```

## Notes

- Store render manifests and asset references so review and publish can replay without recomputing.
- Template-based rendering is preferred over expensive generative video for MVP.
