# AGENTS.md

## Purpose

This repository is for a human-in-the-loop system that turns trend signals into reviewed social-media content and then publishes or exports it safely.

The project goal is not "fully autonomous virality". The goal is to build the smallest reliable end-to-end pipeline that can:

1. ingest trend signals,
2. score and deduplicate topics,
3. generate draft content and media bundles,
4. enforce compliance and review gates,
5. publish to one platform first,
6. keep a full audit trail for every decision and asset.

Codex should optimize for correctness, auditability, and incremental delivery, not for maximum automation.

## Mandatory Context

Before making architectural changes, feature plans, or new modules, treat these files as the primary product context:

- `docs/references/MVP voor een human‑in‑the‑loop trend → content → publicatie pipeline.md`
- `docs/references/Geautomatiseerd verdienen met trendanalyse en AI-contentproductie voor socials.md`

These documents define the product boundaries:

- human-in-the-loop is required in the MVP,
- compliance gates are first-class, not polish,
- one platform end-to-end beats shallow multi-platform support,
- SerpApi is the pragmatic trend source for MVP,
- the official Google Trends API is not a stable MVP dependency,
- YouTube is the preferred first publish adapter,
- metrics, idempotency, and traceability are non-negotiable.

If implementation decisions conflict with these documents, follow the documents unless the user explicitly overrides them.

## Product Rules

Assume the MVP is only "done" when the following are true:

- The pipeline works end-to-end: ingest -> scoring -> draft -> compliance -> review -> publish/export.
- Retries are idempotent and do not create duplicate drafts, assets, or posts.
- Every output can be traced to source signals, prompts, model/version, assets, and publish result.
- Secrets are never stored in code or plain-text fixtures.
- Monitoring exists for failed jobs, API quota/rate-limit pressure, and publish success.
- The review step is real and cannot be silently bypassed.

Do not build features that imply guaranteed revenue, guaranteed reach, or fully hands-off publishing. The research explicitly rejects those assumptions.

## Default Technical Direction

Until the user says otherwise, build toward Architecture A from the research docs:

- backend/API: FastAPI
- async/background execution: queue workers
- database: Postgres
- asset storage: object storage
- observability: structured logs, error tracking, metrics

Prefer a monolith plus queue for MVP over microservices. Use explicit modules and interfaces so the system can evolve into an event-driven pipeline later without rewriting the domain model.

## Core Pipeline

The default pipeline is:

1. Scheduler triggers ingest.
2. Ingest fetches trend signals.
3. Scoring ranks, deduplicates, and risk-screens topics.
4. LLM generation creates a draft pack.
5. Compliance validates copyright, disclosure, and AI-labeling requirements.
6. Media assembly builds renderable assets.
7. Review UI lets a human approve, reject, or edit.
8. Publish adapter uploads or exports.
9. Monitoring records operational and business metrics.

Keep this pipeline explicit in code. Avoid hidden cross-module side effects.

## FSD Requirement

This project should be built with FSDs: functional specification documents for each significant module or feature slice.

Every new substantial module must have an FSD before or alongside implementation. "Substantial" includes:

- a new external integration,
- a new pipeline stage,
- a new durable data model,
- a new compliance gate,
- a new publish adapter,
- a new review workflow,
- a new orchestration or scheduling mechanism.

## FSD Minimum Contents

Each FSD should capture, at minimum:

- module name,
- owner,
- goal,
- in-scope and out-of-scope behavior,
- inputs and outputs with schemas,
- dependencies: internal and external,
- auth method and rate-limit assumptions for external APIs,
- idempotency strategy,
- security handling for secrets and sensitive data,
- compliance checks,
- error handling and retry rules,
- observability and success metrics,
- test strategy: unit, integration, and e2e.

Use this baseline structure:

```yaml
module: <name>
owner: <owner>
goal: <goal>
scope:
  in: []
  out: []
interfaces:
  inputs: []
  outputs: []
dependencies:
  internal: []
  external_apis: []
idempotency:
  key: <deterministic key>
  behavior_on_retry: <rules>
security:
  secrets: <storage rules>
  data_classification: <public/internal/personal>
  logging_redaction: <rules>
  token_storage: <rules>
compliance_checks: []
error_handling:
  retries: <policy>
  fallbacks: <policy>
  alerting: <policy>
metrics: []
tests:
  unit: <scope>
  integration: <scope>
  e2e: <scope>
```

## Where FSDs Go

Store FSDs under `docs/fsd/`.

Use one file per module or feature. Recommended naming:

- `docs/fsd/ingest.serpapi-trending-now.md`
- `docs/fsd/scoring.topic-ranking.md`
- `docs/fsd/generation.draft-pack.md`
- `docs/fsd/compliance.policy-gate.md`
- `docs/fsd/review.approval-ui.md`
- `docs/fsd/publish.youtube.md`

If templates are added later, store them under `docs/templates/` and reference them from the relevant FSD instead of duplicating prompt or workflow text across documents.

## Initial Module Breakdown

Unless there is a strong reason to deviate, use this MVP module split:

- `ingest`: trend collection from SerpApi and optional enrichment providers
- `scoring`: freshness, novelty, feasibility, geo-fit, and risk ranking
- `generation`: script/title/caption/tag/CTA generation
- `compliance`: copyright, disclosure, AI-labeling, and policy gating
- `media_assembly`: TTS, captions, thumbnails, render bundle creation
- `review`: human approval/edit/reject flow
- `publish`: platform adapters, starting with YouTube
- `monitoring`: logs, metrics, audit trail, alerts

Design these as replaceable modules with strict interfaces.

## Data and State Rules

Model the system around a durable content unit with explicit lifecycle states. The research baseline is:

- `INGESTED`
- `SCORED`
- `DRAFTED`
- `ASSEMBLED`
- `REVIEWED`
- `PUBLISHED` or `EXPORTED`

All state transitions should be explicit and persisted.

Every content item should retain references to:

- source trend/topic signals,
- scoring rationale,
- prompt/template version,
- model/provider version,
- generated assets,
- reviewer decision,
- publish target and result,
- timestamps for each stage.

## Compliance Rules

Compliance is part of the core domain model. Do not treat it as a post-processing concern.

At minimum, design for:

- copyright-safe assets only,
- ad and affiliate disclosure support,
- AI/synthetic/altered content labeling where platform rules require it,
- secure OAuth/token handling,
- least-privilege scopes,
- auditable publishing decisions.

If a feature would create unclear policy exposure, default to manual review or export-only behavior.

## External API Posture

Use pragmatic, MVP-safe assumptions:

- Trend source default: SerpApi.
- Do not make the official Google Trends API a critical dependency.
- First publish adapter: YouTube.
- Additional platforms should be implemented as adapters, not hard-coded into core logic.

When integrating external APIs, always document:

- auth flow,
- quota/rate-limit assumptions,
- retry and backoff policy,
- audit or review requirements,
- sandbox/test limitations,
- idempotency behavior on partial failure.

## Repository Conventions

Because the repo is currently documentation-first, Codex should create structure deliberately rather than scattering files.

Preferred top-level layout as code is added:

- `api/` for HTTP/API and review endpoints
- `workers/` for background jobs
- `core/` for config, shared settings, and infrastructure wiring
- `db/` for migrations and persistence
- `pipelines/` for orchestrated stage logic
- `docs/fsd/` for functional specs
- `docs/references/` for source research
- `docs/templates/` for reusable templates and prompt assets

If the user chooses a different framework or layout later, preserve the same architectural boundaries even if folder names change.

## How Codex Should Work Here

When implementing in this repo, Codex should:

- read the relevant FSDs before changing module behavior,
- create or update an FSD when adding a new module or changing a module contract,
- preserve human review as a hard gate in the MVP,
- prefer incremental vertical slices over broad scaffolding without behavior,
- favor typed schemas and explicit interfaces,
- keep retry behavior safe and deterministic,
- add logging and metrics with each pipeline stage,
- document assumptions when platform behavior is uncertain.

Codex should not:

- assume multi-platform support is required before one adapter works well,
- bypass audit trail requirements,
- introduce hidden automation that skips review,
- mix compliance logic into unrelated modules when a dedicated gate is clearer,
- optimize for virality claims or monetization promises,
- build around unstable or access-restricted APIs unless the user explicitly chooses that risk.

## Definition of Done for Changes

A meaningful implementation change is only complete when most of the following are true:

- the relevant FSD exists and matches the implementation,
- interfaces and state transitions are explicit,
- failure and retry behavior is defined,
- logs and metrics are included,
- secrets handling is safe,
- compliance impact is addressed,
- tests cover the contract at the right level,
- the change fits the MVP architecture instead of fighting it.

## Current State

At the moment, this repository contains research and no implementation code. Codex should treat the next phase as guided bootstrap work:

1. establish the repo structure,
2. write FSDs for the MVP modules,
3. implement one end-to-end path,
4. keep the architecture narrow until the first platform flow is reliable.
