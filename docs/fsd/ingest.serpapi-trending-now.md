# FSD: `ingest.serpapi-trending-now`

## Summary

Collect trend signals from SerpApi Trending Now and persist them as normalized `TopicSignal` records for downstream scoring.

## Module

```yaml
module: ingest.serpapi-trending-now
owner: TBD
goal: "Fetch daily trend signals for configured geos/time windows and persist them as canonical topic inputs."
scope:
  in:
    - scheduled ingest runs
    - SerpApi Trending Now requests
    - normalization of raw provider payloads
    - deduplication at ingest boundary
    - persistence of source payload references and metadata
  out:
    - topic ranking logic
    - topic selection for publishing
    - content generation
    - platform-specific publishing
interfaces:
  inputs:
    - name: IngestRunRequest
      schema:
        geo: "str"
        hours: "int"
        category_id: "int|null"
        source: "Literal['serpapi_trending_now']"
  outputs:
    - name: TopicSignal[]
      schema:
        topic_id: "str"
        title: "str"
        geo: "str"
        hours_window: "int"
        captured_at: "datetime"
        provider: "str"
        provider_signal: "dict"
        source_payload_ref: "str"
dependencies:
  internal:
    - scheduler
    - config
    - database
    - audit logging
  external_apis:
    - provider: serpapi_google_trends_trending_now
      auth: api_key
      rate_limits: "plan based; exact limits depend on account tier"
      docs_ref: "docs/references/MVP voor een human‑in‑the‑loop trend → content → publicatie pipeline.md"
idempotency:
  key: "sha256(source+geo+hours+category_id+date_bucket)"
  behavior_on_retry: "A retried run upserts the same TopicSignal set and never creates duplicate ingest records for the same provider snapshot."
security:
  secrets: "SerpApi key stored in env or secret manager only."
  data_classification: "internal"
  logging_redaction: "Never log full API keys or raw auth headers."
  token_storage: "N/A"
compliance_checks: []
error_handling:
  retries: "Exponential backoff for transient 5xx/network errors; bounded retries."
  fallbacks: "Mark run as failed and alert; do not synthesize fake trend data."
  alerting: "Alert on repeated provider failures, empty result sets, or schema drift."
metrics:
  - name: ingest_run_success_total
    type: counter
    target: ">= 1 successful scheduled run per configured window"
  - name: ingest_topics_count
    type: gauge
    target: "non-zero for healthy geos"
  - name: ingest_latency_ms
    type: histogram
    target: "< 5000ms p95"
tests:
  unit: "payload normalization, dedup key generation, schema mapping"
  integration: "mock SerpApi responses and persistence layer"
  e2e: "scheduled ingest creates TopicSignal rows and audit events"
```

## Notes

- Default provider is SerpApi, not the official Google Trends API.
- Raw provider payloads should be preserved by reference for traceability and replay.
- Ingest should stay provider-focused and avoid topic ranking decisions.
