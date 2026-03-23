# FSD: `review.approval-ui`

## Summary

Provide the mandatory human-in-the-loop approval interface for inspecting, editing, approving, rejecting, or holding generated content.

## Module

```yaml
module: review.approval-ui
owner: TBD
goal: "Give a human reviewer enough context to safely approve content without leaving the system."
scope:
  in:
    - API-backed review candidate listing for the current MVP slice
    - display of trend source context
    - display of scoring rationale
    - display of draft outputs and optional future render outputs
    - display of compliance flags and required disclosures
    - edit, approve, reject, and hold actions
  out:
    - autonomous publishing without review
    - advanced analytics dashboards
interfaces:
  inputs:
    - name: ReviewCandidate
      schema:
        topic_signal_ref: "str"
        ranked_topic_ref: "str"
        draft_pack_ref: "str"
        compliance_decision_ref: "str"
        render_bundle_ref: "str|null"
        compliance_status: "Literal['pass','needs_review','fail']"
        allowed_actions: "list[Literal['approved','rejected','hold']]"
  outputs:
    - name: ReviewDecision
      schema:
        review_id: "str"
        status: "Literal['approved','rejected','hold']"
        editor_notes: "str|null"
        edited_fields: "dict"
        reviewer_id: "str"
        reviewed_at: "datetime"
dependencies:
  internal:
    - api
    - authn/authz
    - audit logging
    - persistence
  external_apis: []
idempotency:
  key: "sha256(compliance_decision_id+reviewer_id+status+edited_fields+render_bundle_ref)"
  behavior_on_retry: "Duplicate submit attempts with the same payload return the same review decision; terminal decisions block conflicting follow-up submissions."
security:
  secrets: "Session and auth secrets managed centrally."
  data_classification: "internal"
  logging_redaction: "Audit decisions are logged; secrets and tokens never shown in UI payloads."
  token_storage: "Session tokens handled by application auth layer."
compliance_checks:
  - name: review_required
    rule: "Content cannot transition to publish-ready without an explicit approved ReviewDecision."
error_handling:
  retries: "UI retries should be safe for read operations; write operations are deduplicated by idempotency key."
  fallbacks: "In the current pre-media slice, render_bundle_ref is nullable and review operates on draft plus compliance data only."
  alerting: "Alert on repeated failed review submissions or authorization errors."
metrics:
  - name: review_approval_total
    type: counter
    target: "informational"
  - name: review_rejection_total
    type: counter
    target: "informational"
  - name: review_cycle_time_ms
    type: histogram
    target: "decrease over time without weakening quality"
tests:
  unit: "state transition guards, edit serialization, permission checks"
  integration: "review decision persistence and audit events"
  e2e: "candidate appears in UI and approved item becomes publish-eligible"
```

## Notes

- This module is a hard requirement for the MVP.
- Review must expose enough provenance for a human to understand why a topic and draft exist.
- In the current slice, only compliance `pass` candidates may be approved. `needs_review` and `fail` candidates can only be held or rejected until manual remediation is implemented.
