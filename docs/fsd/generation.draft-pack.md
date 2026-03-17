# FSD: `generation.draft-pack`

## Summary

Generate structured draft content packs from ranked topics, including scripts, titles, captions, tags, and compliance hints.

## Module

```yaml
module: generation.draft-pack
owner: TBD
goal: "Produce a reusable draft pack for each selected topic with clear provenance and prompt/model traceability."
scope:
  in:
    - prompt/template selection
    - LLM generation for scripts and metadata
    - generation provenance capture
    - compliance hint generation for downstream gate
  out:
    - final compliance decisions
    - media rendering
    - publishing
interfaces:
  inputs:
    - name: RankedTopic
      schema:
        topic_id: "str"
        score: "float"
        risk_level: "str"
        score_breakdown: "dict"
    - name: GenerationProfile
      schema:
        format: "Literal['short','long']"
        platform_target: "str"
        tone: "str"
        language: "str"
  outputs:
    - name: DraftPack
      schema:
        draft_id: "str"
        topic_id: "str"
        hook: "str"
        outline: "list[str]"
        script: "str"
        titles: "list[str]"
        captions: "list[str]"
        tags: "list[str]"
        cta: "str"
        compliance_hints: "dict"
        prompt_version: "str"
        model_version: "str"
dependencies:
  internal:
    - scoring output store
    - template library
    - audit logging
  external_apis:
    - provider: llm_provider
      auth: api_key
      rate_limits: "provider specific"
      docs_ref: "docs/references/Geautomatiseerd verdienen met trendanalyse en AI-contentproductie voor socials.md"
idempotency:
  key: "sha256(topic_id+generation_profile+prompt_version+model_version)"
  behavior_on_retry: "Retry should return the same stored DraftPack for the same deterministic generation request unless explicitly version-bumped."
security:
  secrets: "LLM credentials stored in env or secret manager."
  data_classification: "internal"
  logging_redaction: "Do not log raw secrets; sample prompt content only where needed for debugging."
  token_storage: "N/A"
compliance_checks:
  - name: disclosure_hinting
    rule: "DraftPack includes machine-generated hints for ad disclosure and altered-content labeling, but these hints are advisory until compliance review."
error_handling:
  retries: "Retry transient provider errors with bounded backoff."
  fallbacks: "If generation fails, mark topic as generation_failed and allow manual retry."
  alerting: "Alert on abnormal provider error rates or token spend spikes."
metrics:
  - name: generation_requests_total
    type: counter
    target: "tracks selected topics"
  - name: generation_success_total
    type: counter
    target: "> 95% after provider stabilization"
  - name: generation_cost_estimate
    type: histogram
    target: "monitor budget drift"
tests:
  unit: "prompt assembly, provenance capture, schema validation"
  integration: "mock LLM provider and persistence"
  e2e: "RankedTopic to DraftPack flow with stored prompt/model lineage"
```

## Notes

- Prompt and model versions must be first-class fields.
- Output quality should be optimized for editability in review, not for blind autopublish.
