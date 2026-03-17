# FSD: `publish.youtube`

## Summary

Publish approved content to YouTube as the first supported platform adapter, starting with a safe MVP path such as unlisted upload.

## Module

```yaml
module: publish.youtube
owner: TBD
goal: "Upload approved content to YouTube with auditable API usage, safe defaults, and clear publish results."
scope:
  in:
    - OAuth-based YouTube uploads
    - metadata mapping from approved content to YouTube fields
    - unlisted-first MVP publishing
    - persistence of publish request and response metadata
    - quota-aware retries and error handling
  out:
    - multi-platform fanout
    - monetization management
    - channel strategy
interfaces:
  inputs:
    - name: ApprovedContent
      schema:
        review_id: "str"
        draft_id: "str"
        render_bundle_ref: "str"
        title: "str"
        description: "str"
        tags: "list[str]"
        disclosure_flags: "list[str]"
        label_flags: "list[str]"
    - name: PublishRequest
      schema:
        channel_id: "str"
        privacy_status: "Literal['private','unlisted','public']"
        schedule_at: "datetime|null"
  outputs:
    - name: PublishResult
      schema:
        publish_id: "str"
        platform: "Literal['youtube']"
        remote_id: "str|null"
        status: "Literal['submitted','uploaded','failed']"
        privacy_status: "str"
        quota_cost_estimate: "int|null"
        provider_response_ref: "str|null"
dependencies:
  internal:
    - auth token store
    - object storage
    - audit logging
    - persistence
  external_apis:
    - provider: youtube_data_api
      auth: oauth_2_user_context
      rate_limits: "quota based; default daily quota applies per project"
      docs_ref: "docs/references/MVP voor een human‑in‑the‑loop trend → content → publicatie pipeline.md"
idempotency:
  key: "sha256(review_id+channel_id+privacy_status+render_bundle_ref)"
  behavior_on_retry: "If upload state is uncertain, reconcile using stored provider responses before attempting a new upload."
security:
  secrets: "OAuth client secrets and refresh tokens stored encrypted at rest."
  data_classification: "internal"
  logging_redaction: "Never log access tokens, refresh tokens, or full provider auth payloads."
  token_storage: "Encrypted at rest with least-privilege access."
compliance_checks:
  - name: review_approved
    rule: "Only explicitly approved content may publish."
  - name: labeling_forwarded
    rule: "Required altered/synthetic flags must be mapped into the publish payload or accompanying workflow."
error_handling:
  retries: "Retry transient upload failures with backoff; do not duplicate uploads on ambiguous outcomes."
  fallbacks: "If API publish fails, preserve an export-ready bundle and detailed failure record for manual intervention."
  alerting: "Alert on auth failures, quota exhaustion, or repeated provider errors."
metrics:
  - name: youtube_publish_success_total
    type: counter
    target: "improve toward stable daily publishing"
  - name: youtube_publish_failure_total
    type: counter
    target: "investigate all failures"
  - name: youtube_quota_cost_estimate
    type: histogram
    target: "stay within budgeted quota"
tests:
  unit: "metadata mapping, idempotency key creation, state guards"
  integration: "OAuth token retrieval and mocked upload flow"
  e2e: "approved content transitions to uploaded status with persisted provider metadata"
```

## Notes

- YouTube is the first publish adapter by default.
- MVP should prefer `unlisted` upload to reduce the blast radius of mistakes.
