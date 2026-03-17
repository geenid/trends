# FSD: `scoring.topic-ranking`

## Summary

Convert raw trend signals into ranked candidate topics using freshness, geo fit, novelty, feasibility, and policy risk heuristics.

## Module

```yaml
module: scoring.topic-ranking
owner: TBD
goal: "Reduce raw trend signals into a small ranked set of candidate topics suitable for draft generation."
scope:
  in:
    - ranking TopicSignal inputs
    - deduplicating near-identical topics
    - assigning feasibility and risk heuristics
    - producing explainable score breakdowns
  out:
    - final editorial approval
    - full policy adjudication
    - script generation
interfaces:
  inputs:
    - name: TopicSignal[]
      schema: "See ingest TopicSignal output"
  outputs:
    - name: RankedTopic[]
      schema:
        topic_id: "str"
        score: "float"
        score_breakdown: "dict"
        novelty_cluster_id: "str"
        risk_level: "Literal['low','medium','high']"
        feasibility: "Literal['low','medium','high']"
        selected_for_generation: "bool"
dependencies:
  internal:
    - ingest topic store
    - embeddings or similarity service
    - config
    - audit logging
  external_apis: []
idempotency:
  key: "sha256(sorted_topic_ids+scoring_version+date_bucket)"
  behavior_on_retry: "Same scoring version over same inputs produces identical rankings and selection flags."
security:
  secrets: "No direct secrets expected unless an external embeddings provider is used."
  data_classification: "internal"
  logging_redaction: "Do not log unnecessary raw payload blobs."
  token_storage: "N/A"
compliance_checks:
  - name: preliminary_policy_risk
    rule: "Topics with high policy risk are flagged and require stricter downstream review."
error_handling:
  retries: "Retry transient infra failures; do not retry deterministic scoring exceptions without code/config changes."
  fallbacks: "If embeddings are unavailable, fall back to string-normalization dedup and continue with degraded quality."
  alerting: "Alert on empty ranked output from non-empty ingest input."
metrics:
  - name: scoring_topics_in_total
    type: counter
    target: "tracks ingest volume"
  - name: scoring_topics_selected_total
    type: counter
    target: "bounded by configured daily generation cap"
  - name: scoring_high_risk_ratio
    type: gauge
    target: "informational; monitor drift"
tests:
  unit: "score math, dedup clustering, risk heuristic rules"
  integration: "ingest-to-scoring pipeline using fixture TopicSignal sets"
  e2e: "scheduled scoring produces RankedTopic outputs with persisted rationale"
```

## Notes

- Score breakdowns must be explainable in the review UI.
- This module recommends candidates; it does not replace editorial judgement.
