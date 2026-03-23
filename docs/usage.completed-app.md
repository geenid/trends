# Completed App Usage

## Purpose

This document describes how the app should be used once the MVP pipeline is complete.

It is a target-state operator guide for the intended end-to-end product:

1. ingest trend signals,
2. score and deduplicate topics,
3. generate draft content and media bundles,
4. run compliance checks,
5. require human review,
6. publish or export safely,
7. keep a full audit trail.

This is not the same as the current implementation status. For the app as it exists today, use [docs/usage.current-app.md](/home/dennis/repos/man-in-the-middle/docs/usage.current-app.md).

## What "Completed" Means Here

The app should be considered operationally complete for the MVP when all of these are true:

- the pipeline works end-to-end from ingest to publish or export,
- retries are idempotent,
- every output is traceable back to source signals and prompts,
- review is a real gate and cannot be bypassed silently,
- compliance checks are part of the main flow,
- one publish adapter works reliably, starting with YouTube,
- monitoring and audit coverage exist across all stages.

## Target User Flow

The completed app is expected to be used in this order:

1. configure environment and credentials,
2. run or trigger ingest,
3. inspect scored topics,
4. review generated draft packs,
5. review compliance flags,
6. approve, reject, or edit content,
7. publish to YouTube or export,
8. inspect audit trail and operational metrics.

## Expected Main Areas

The completed app should expose these functional areas:

- health and operational status
- ingest trigger and ingest history
- scored topic queue
- draft pack preview
- compliance decision view
- review and approval UI
- publish or export actions
- audit trail and monitoring views

## Prerequisites

Before using the completed app, these should be configured:

- application `.env` or secret-managed configuration
- Postgres
- object storage for assets
- queue and worker runtime
- valid `SERPAPI_API_KEY`
- valid YouTube OAuth credentials
- any LLM and media provider credentials required by the chosen implementation

Minimum categories of configuration:

```env
APP_ENV=prod
PUBLIC_BASE_URL=https://your-domain
DATABASE_URL=postgresql+psycopg://...
OBJECT_STORAGE_BUCKET=...
SERPAPI_API_KEY=...
YOUTUBE_CLIENT_ID=...
YOUTUBE_CLIENT_SECRET=...
YOUTUBE_REDIRECT_URI=https://your-domain/auth/youtube/callback
LLM_API_KEY=...
REDIS_URL=redis://...
```

## Start And Verify The System

In a completed setup, the system should usually run as:

- API service
- worker service
- database
- object storage integration
- optional scheduler

First checks:

```bash
curl https://your-domain/health
```

What healthy should mean:

- API is up,
- database is reachable,
- worker path is healthy enough for queued tasks,
- core dependencies are correctly configured.

## End-To-End Usage

### 1. Trigger Ingest

The operator triggers an ingest run manually or via scheduler.

Typical request shape:

```json
{
  "geo": "NL",
  "hours": 24,
  "source": "serpapi_trending_now"
}
```

Expected result:

- an ingest run is created or reused idempotently,
- raw trend signals are fetched,
- normalized `TopicSignal` rows are persisted,
- ingest audit events are written.

### 2. Inspect Scored Topics

After ingest, topics should be scored and deduplicated.

The operator should be able to inspect:

- topic title,
- source geo and freshness,
- ranking rationale,
- novelty and feasibility signals,
- risk flags,
- why a topic was kept or filtered.

This is the point where the system narrows many signals into a manageable shortlist.

### 3. Review Draft Packs

For approved scored topics, the app should generate a draft pack containing:

- title variants,
- script,
- caption text,
- tags or hashtags,
- CTA options,
- media plan,
- prompt and model version references.

The operator should be able to inspect both the generated content and the provenance behind it.

### 4. Run Compliance Gate

Before media assembly or publication, the app should show compliance results.

At minimum the operator should see:

- copyright status,
- disclosure requirements,
- AI or synthetic media labeling requirements,
- platform-specific warnings,
- whether the item may proceed, needs manual review, or must be blocked.

If a compliance rule is unclear, the item should default to hold or manual review, not automatic publish.

### 5. Assemble Media

For items that pass compliance, the app should create or collect a render bundle.

The operator should be able to inspect:

- thumbnail,
- captions or subtitles,
- voice-over or media asset references,
- final media bundle status,
- asset lineage and storage references.

### 6. Human Review

This is a required MVP gate.

The reviewer should be able to:

- approve,
- reject,
- edit content,
- add notes,
- confirm platform disclosure choices,
- select publish versus export.

Expected review outcome states:

- approved
- rejected
- needs changes
- held

Nothing publishable should bypass this step.

### 7. Publish Or Export

For the MVP, the first real publish target should be YouTube.

The operator should be able to:

- publish as unlisted,
- export instead of publish,
- inspect upload result,
- inspect platform response metadata,
- retry safely without duplicate publishing.

Expected publish behavior:

- publish adapter uses stored approved assets and metadata,
- retries are idempotent,
- publish results are persisted,
- audit events capture who approved and what was published.

### 8. Inspect Monitoring And Audit Trail

After publish or export, the operator should be able to inspect:

- full stage history,
- audit events,
- provider errors,
- quota pressure,
- publish success and failure counts,
- stage latency,
- links between content item, ingest run, generated assets, and publish result.

## What A Successful Completed Flow Looks Like

A successful content item should have a visible chain like this:

1. ingest run succeeded,
2. topic signal persisted,
3. topic scored and selected,
4. draft pack generated,
5. compliance gate passed, failed, or was manually resolved after review,
6. render bundle assembled,
7. reviewer approved,
8. publish succeeded or export completed,
9. audit trail links all steps.

## How To Use It Correctly

The intended operator workflow for the completed app is:

1. verify health,
2. trigger or confirm ingest,
3. review the shortlist, not raw provider noise,
4. inspect compliance before approval,
5. edit where needed,
6. publish only approved items,
7. inspect metrics and audit trail after publication.

The system is explicitly not designed for:

- fully hands-off viral publishing,
- skipping review,
- silent compliance bypasses,
- unclear asset sourcing,
- opaque decisions with missing traceability.

## Recommended Daily Workflow

For a normal operating day:

1. check `/health` and recent failures,
2. trigger or confirm the scheduled ingest,
3. review top scored topics,
4. open the generated draft packs for likely candidates,
5. resolve compliance flags,
6. approve the best item or items,
7. publish to YouTube as unlisted first if appropriate,
8. confirm publish result and audit chain.

## Common Failure Points In The Completed App

### Ingest failures

Typical causes:

- SerpApi credential issues,
- invalid provider parameters,
- provider outages,
- schema drift,
- duplicate or empty result sets.

### Scoring issues

Typical causes:

- poor deduplication,
- weak risk heuristics,
- geo mismatch,
- low-quality novelty filtering.

### Generation issues

Typical causes:

- generic scripts,
- hallucinated claims,
- mismatch between topic and target platform,
- missing provenance metadata.

### Compliance issues

Typical causes:

- unclear asset rights,
- missing disclosure text,
- missing or incorrect altered-content labeling,
- ambiguous policy cases left unresolved before review.
- AI-labeling not applied where required,
- policy-sensitive topics not being held.

### Review issues

Typical causes:

- unclear reviewer decision states,
- lack of edit history,
- missing reviewer attribution,
- accidental bypass of approval gate.

### Publish issues

Typical causes:

- OAuth token problems,
- platform quota limits,
- invalid media bundle,
- duplicate publish attempts,
- platform-specific policy rejection.

## How To Know The Completed App Is Working Properly

The completed app is working correctly when:

- ingest creates durable signals,
- scoring produces a sensible shortlist,
- generation creates inspectable draft packs,
- compliance catches risky items,
- review decisions are explicit and persisted,
- publish works for approved items,
- retries do not duplicate drafts or posts,
- audit records connect every stage,
- operators can explain why an item was published.

## Suggested Verification Checklist

When checking a completed environment, verify:

1. `GET /health` is healthy
2. ingest succeeds for a valid request
3. topic signals are visible
4. scoring outputs a ranked shortlist
5. draft packs are generated with provenance metadata
6. compliance flags are visible
7. reviewer actions are required before publish
8. approved content publishes or exports successfully
9. audit events exist for every stage
10. rerunning the same job does not create duplicates

## Relationship To The Current App

This document is the target-state reference.

Use [docs/usage.current-app.md](/home/dennis/repos/man-in-the-middle/docs/usage.current-app.md) for the current implemented behavior.

Use this document when:

- planning the next slices,
- reviewing whether the app is converging on the MVP,
- checking whether new modules fit the intended operator workflow.
