# FSD: `compliance.policy-gate`

## Summary

Evaluate draft packs and asset plans against copyright, advertising, and AI-labeling requirements before media assembly or publishing.

## Module

```yaml
module: compliance.policy-gate
owner: TBD
goal: "Prevent unsafe, non-compliant, or non-auditable content from progressing without explicit human review."
scope:
  in:
    - copyright checks
    - disclosure requirement detection
    - AI/synthetic media labeling assessment
    - policy risk flags for reviewer attention
    - pass/block/needs-review decisions
  out:
    - final legal signoff
    - direct publishing
interfaces:
  inputs:
    - name: DraftPack
      schema: "See generation DraftPack output"
    - name: AssetPlan
      schema:
        asset_sources: "list[dict]"
        uses_tts: "bool"
        uses_synthetic_visuals: "bool"
        affiliate_links_present: "bool"
  outputs:
    - name: ComplianceDecision
      schema:
        decision_id: "str"
        draft_id: "str"
        status: "Literal['pass','block','needs_review']"
        flags: "list[str]"
        required_disclosures: "list[str]"
        required_labels: "list[str]"
        rationale: "dict"
dependencies:
  internal:
    - generation output store
    - policy rules config
    - audit logging
  external_apis: []
idempotency:
  key: "sha256(draft_id+asset_plan_hash+policy_rules_version)"
  behavior_on_retry: "Repeated evaluation with same inputs produces the same decision until policy version changes."
security:
  secrets: "No direct secrets expected."
  data_classification: "internal"
  logging_redaction: "Preserve rationale without leaking secrets or unrelated PII."
  token_storage: "N/A"
compliance_checks:
  - name: copyright
    rule: "Only owned, licensed, or explicitly allowed assets may pass."
  - name: ads_disclosure
    rule: "Affiliate or sponsored content must emit clear disclosure requirements."
  - name: aigc_labeling
    rule: "Synthetic or meaningfully altered realistic media must emit required labeling flags."
error_handling:
  retries: "Only retry infra failures; deterministic rule failures should not be retried."
  fallbacks: "Default ambiguous cases to needs_review, not pass."
  alerting: "Alert on repeated blocked outputs for the same rule family, which may indicate bad upstream templates."
metrics:
  - name: compliance_pass_total
    type: counter
    target: "informational"
  - name: compliance_block_total
    type: counter
    target: "investigate drift and false positives"
  - name: compliance_needs_review_total
    type: counter
    target: "expected in MVP"
tests:
  unit: "rule evaluation, disclosure mapping, label mapping"
  integration: "DraftPack plus AssetPlan evaluation against policy fixtures"
  e2e: "Blocked and needs_review decisions propagate to review workflow"
```

## Notes

- Ambiguity is resolved in favor of human review.
- This gate is mandatory and should not be bypassed in the MVP.
