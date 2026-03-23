# Current App Usage

## Purpose

This document explains how to use the app in its current development state.

It is not a description of the full MVP target. It is a practical operator/developer guide for the slices that already exist so you can:

- run the app correctly,
- send valid requests,
- confirm the current behavior,
- spot regressions during development.

## Current Scope

Right now the app exposes these working areas:

- `GET /health`
- `POST /ingest/runs`
- `GET /ingest/runs`
- `POST /scoring/runs`
- `GET /scoring/runs`
- `GET /scoring/runs/{scoring_run_id}/topics`
- `POST /generation/runs`
- `GET /generation/runs`
- `GET /generation/runs/{generation_run_id}/drafts`
- `POST /compliance/runs`
- `GET /compliance/runs`
- `GET /compliance/runs/{compliance_run_id}/decisions`
- `GET /review/candidates/{compliance_run_id}`
- `POST /review/decisions`
- `GET /review/decisions`

The current implemented vertical slice is:

1. accept an ingest request,
2. create or reuse an idempotent ingest run for the day,
3. call SerpApi Trending Now,
4. normalize and persist `TopicSignal` rows,
5. move the ingest run through `queued -> running -> succeeded/failed`,
6. write ingest audit events for create/start/completion/failure,
7. accept a scoring request for a succeeded ingest run,
8. rank and deduplicate topic signals,
9. persist ranked topics and selection flags,
10. write scoring audit events for create/start/completion/failure,
11. accept a generation request for a succeeded scoring run,
12. generate draft packs only for ranked topics with `selected_for_generation=true`,
13. persist `generation_runs` and `draft_packs` with prompt/model/provider lineage,
14. write generation audit events for create/start/completion/failure,
15. accept a compliance request for a succeeded generation run,
16. evaluate persisted draft packs against compliance checks using optional per-draft asset plans,
17. persist `compliance_runs` and `compliance_decisions` with upstream ingest/scoring/generation lineage,
18. store explicit gate outcomes per draft pack as `pass`, `needs_review`, or `fail`,
19. write compliance audit events for create/start/completion/failure,
20. expose review candidates for succeeded compliance runs,
21. persist idempotent review decisions with reviewer identity and edit payloads,
22. move draft packs to `REVIEWED` only after an explicit approval,
23. write review audit events for recorded decisions.

This is still an early ingest-through-review slice. Media assembly and publish are not yet wired end-to-end.

## Prerequisites

You need:

- a local `.env` file,
- Postgres running,
- the Adminer GUI is optional but available for inspecting and editing Postgres data,
- the database migrated,
- a valid `SERPAPI_API_KEY`.

Minimum relevant env values:

```env
APP_ENV=dev
DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/man_in_the_middle
SERPAPI_API_KEY=your_real_key_here
```

## Start The App

From the repo root:

```bash
make dev-up
make migrate
make run-api
```

The API should be available at:

```text
http://127.0.0.1:8000
```

The Postgres GUI should be available at:

```text
http://127.0.0.1:8080
```

Adminer login values:

- system: `PostgreSQL`
- server: `postgres`
- username: `postgres`
- password: `postgres`
- database: `man_in_the_middle`

## Fast Sanity Check

Check health first:

```bash
curl http://127.0.0.1:8000/health
```

Expected shape:

```json
{"status":"ok","database":"ok"}
```

If this fails, do not test ingest yet. Fix database or app startup first.

## How To Use Ingest Correctly

### Valid Request Rules

Use these rules for `POST /ingest/runs`:

- `source` must be `serpapi_trending_now`
- `geo` must be a 2-letter uppercase country code such as `NL` or `US`
- `hours` must be one of `4`, `24`, `48`, or `168`
- `category_id` is optional and should usually be omitted unless you know a valid SerpApi category id

Do not use placeholder values like:

- `geo: "string"`
- `hours: 0`
- `category_id: 0`

Those are invalid and will be rejected.

### Recommended First Request

Use this first:

```bash
curl -X POST http://127.0.0.1:8000/ingest/runs \
  -H 'Content-Type: application/json' \
  -d '{"geo":"NL","hours":24,"source":"serpapi_trending_now"}'
```

Example with category:

```bash
curl -X POST http://127.0.0.1:8000/ingest/runs \
  -H 'Content-Type: application/json' \
  -d '{"geo":"US","hours":24,"category_id":15,"source":"serpapi_trending_now"}'
```

## Expected Behavior

On success, `POST /ingest/runs` returns an ingest run record with a `succeeded` status.

Important detail:

- the endpoint is idempotent by day for the same `source + geo + hours + category_id`
- repeating the same request on the same day should return the same ingest run instead of creating duplicates

Example success shape:

```json
{
  "id": "c7f5c0df-8cf1-4c4f-89a8-7e1a8ab8f2f9",
  "source": "serpapi_trending_now",
  "geo": "NL",
  "hours": 24,
  "category_id": null,
  "status": "succeeded",
  "idempotency_key": "...",
  "started_at": "2026-03-17T10:00:00+00:00",
  "finished_at": "2026-03-17T10:00:01+00:00",
  "error_message": null,
  "created_at": "2026-03-17T10:00:00+00:00",
  "updated_at": "2026-03-17T10:00:01+00:00"
}
```

## How To Inspect Results

List recent runs:

```bash
curl http://127.0.0.1:8000/ingest/runs
```

What you should look for:

- the ingest run exists,
- the status is `succeeded`,
- `error_message` is `null`,
- repeated identical requests return the same run id for the same day.

## How To Use Scoring Correctly

Scoring currently runs against a specific succeeded ingest run.

### Valid Scoring Request

Use:

```bash
curl -X POST http://127.0.0.1:8000/scoring/runs \
  -H 'Content-Type: application/json' \
  -d '{"ingest_run_id":"YOUR_INGEST_RUN_ID","scoring_version":"heuristic_v1"}'
```

Rules:

- `ingest_run_id` must refer to an existing ingest run
- that ingest run must already have status `succeeded`
- repeating the same `ingest_run_id + scoring_version` request returns the same scoring run

### Inspect Scoring Runs

```bash
curl http://127.0.0.1:8000/scoring/runs
```

### Inspect Ranked Topics For One Scoring Run

```bash
curl http://127.0.0.1:8000/scoring/runs/YOUR_SCORING_RUN_ID/topics
```

What you should look for:

- ranked topics are returned in score order
- each row has a `score_breakdown`
- `selected_for_generation` is `true` only for the top non-high-risk candidates
- duplicate or near-identical titles are reduced at the scoring boundary

## How To Use Generation Correctly

Generation currently runs against a specific succeeded scoring run.

### Valid Generation Request

Use:

```bash
curl -X POST http://127.0.0.1:8000/generation/runs \
  -H 'Content-Type: application/json' \
  -d '{
    "scoring_run_id":"YOUR_SCORING_RUN_ID",
    "profile":{
      "format":"short",
      "platform_target":"youtube",
      "tone":"informative",
      "language":"en"
    },
    "prompt_version":"draft_pack_v1",
    "provider_name":"internal_template",
    "model_version":"template_v1"
  }'
```

Rules:

- `scoring_run_id` must refer to an existing scoring run
- that scoring run must already have status `succeeded`
- generation only creates drafts for topics where `selected_for_generation` is `true`
- repeating the same `scoring_run_id + profile + prompt_version + provider_name + model_version` request returns the same generation run

### Inspect Generation Runs

```bash
curl http://127.0.0.1:8000/generation/runs
```

### Inspect Draft Packs For One Generation Run

```bash
curl http://127.0.0.1:8000/generation/runs/YOUR_GENERATION_RUN_ID/drafts
```

What you should look for:

- draft packs exist only for selected ranked topics,
- each draft pack keeps `ingest_run_id`, `scoring_run_id`, and `generation_run_id`,
- `prompt_version`, `provider_name`, and `model_version` are persisted,
- `compliance_hints` are present for downstream compliance evaluation.

## How To Use Compliance Correctly

Compliance currently runs against a specific succeeded generation run and consumes persisted draft packs, not raw ranked topics.

### Valid Compliance Request

Use:

```bash
curl -X POST http://127.0.0.1:8000/compliance/runs \
  -H 'Content-Type: application/json' \
  -d '{
    "generation_run_id":"YOUR_GENERATION_RUN_ID",
    "policy_version":"policy_gate_v1",
    "check_version":"manual_checks_v1",
    "asset_plans":[
      {
        "draft_id":"YOUR_DRAFT_ID",
        "asset_plan":{
          "asset_sources":[{"kind":"owned"}],
          "uses_tts":true,
          "uses_synthetic_visuals":true,
          "affiliate_links_present":true,
          "copyright_safe_assets_confirmed":true
        }
      }
    ]
  }'
```

Rules:

- `generation_run_id` must refer to an existing generation run
- that generation run must already have status `succeeded`
- compliance evaluates all persisted draft packs for that generation run
- `asset_plans` are optional, but if provided each `draft_id` must belong to that generation run
- `asset_plans` must not contain duplicate `draft_id` values
- repeating the same `generation_run_id + policy_version + check_version + asset_plans` request returns the same compliance run

### Compliance Check Behavior

Current checks in this slice:

- copyright-safe assets:
  manual placeholder check via `copyright_safe_assets_confirmed`
- ad or affiliate disclosure:
  if `affiliate_links_present=true`, the draft must carry a disclosure hint or it is marked `needs_review`
- YouTube altered or synthetic labeling:
  for `platform_target="youtube"`, a labeling requirement is emitted when synthetic visuals are used or the draft hint indicates altered-content review

Current outcomes:

- `pass`: no blocking or ambiguous issue remains for the checks in scope
- `needs_review`: ambiguity or missing manual confirmation exists
- `fail`: a manual asset check explicitly marked the assets as not copyright-safe

### Inspect Compliance Runs

```bash
curl http://127.0.0.1:8000/compliance/runs
```

### Inspect Compliance Decisions For One Run

```bash
curl http://127.0.0.1:8000/compliance/runs/YOUR_COMPLIANCE_RUN_ID/decisions
```

What you should look for:

- one compliance decision per draft pack in the generation run,
- persisted lineage back to ingest, scoring, and generation,
- stored `policy_version` and `check_version`,
- explicit `status`, `flags`, `required_disclosures`, and `required_labels`,
- rationale that explains why the decision was `pass`, `needs_review`, or `fail`.

## How To Use Review Correctly

Review currently runs against a specific succeeded compliance run and consumes persisted compliance decisions plus draft packs.

### Inspect Review Candidates For One Compliance Run

```bash
curl http://127.0.0.1:8000/review/candidates/YOUR_COMPLIANCE_RUN_ID
```

What you should look for:

- one candidate per compliance decision,
- `allowed_actions` is `approved`, `rejected`, `hold` only when the compliance status is `pass`,
- `allowed_actions` is only `rejected`, `hold` when the compliance status is `needs_review` or `fail`,
- `render_bundle_ref` is currently `null` until media assembly is implemented.

### Submit A Review Decision

Use:

```bash
curl -X POST http://127.0.0.1:8000/review/decisions \
  -H 'Content-Type: application/json' \
  -d '{
    "compliance_decision_id":"YOUR_COMPLIANCE_DECISION_ID",
    "reviewer_id":"reviewer@example.com",
    "status":"approved",
    "editor_notes":"Title adjusted for clarity.",
    "edited_fields":{
      "titles":["Revised title for publish review"]
    }
  }'
```

Rules:

- `compliance_decision_id` must refer to an existing compliance decision
- the parent compliance run must already have status `succeeded`
- repeated identical decision payloads return the same review decision
- once a candidate is `approved` or `rejected`, conflicting follow-up decisions are blocked
- in the current slice, only compliance `pass` decisions may be `approved`
- compliance `needs_review` and `fail` decisions may only be `hold` or `rejected`

### Inspect Recent Review Decisions

```bash
curl http://127.0.0.1:8000/review/decisions
```

What you should look for:

- the persisted reviewer id and review timestamp,
- the stored `edited_fields` payload for auditability,
- `draft_pack_id` lineage back to generation and upstream stages,
- approved items causing the linked draft pack lifecycle state to become `REVIEWED`.

### Inspect Generation Runs

```bash
curl http://127.0.0.1:8000/generation/runs
```

### Inspect Draft Packs For One Generation Run

```bash
curl http://127.0.0.1:8000/generation/runs/YOUR_GENERATION_RUN_ID/drafts
```

What you should look for:

- only selected ranked topics produced draft packs
- every draft row includes `prompt_version`, `provider_name`, and `model_version`
- each draft is linked back to `generation_run_id`, `ranked_topic_id`, `scoring_run_id`, and `ingest_run_id`
- `lifecycle_state` is `DRAFTED`
- repeating the same request reuses the same generation run instead of creating duplicate drafts

## How To Confirm Persistence

If you want to verify the slice more deeply, inspect the database directly.

You can do that either in Adminer at `http://127.0.0.1:8080` or with `psql`.

Example with `psql`:

```bash
psql postgresql://postgres:postgres@localhost:5432/man_in_the_middle
```

Then check:

```sql
select id, source, geo, hours, category_id, status, started_at, finished_at
from ingest_runs
order by created_at desc
limit 10;

select ingest_run_id, title, geo, hours_window, provider
from topic_signals
order by created_at desc
limit 20;

select action, subject_id, created_at
from audit_events
order by created_at desc
limit 20;

select id, ingest_run_id, status, scoring_version, started_at, finished_at
from scoring_runs
order by created_at desc
limit 10;

select scoring_run_id, topic_signal_id, topic_id, score, risk_level, feasibility, selected_for_generation
from ranked_topics
order by created_at desc
limit 20;

select id, scoring_run_id, status, generation_format, platform_target, prompt_version, provider_name, model_version
from generation_runs
order by created_at desc
limit 10;

select generation_run_id, ranked_topic_id, scoring_run_id, ingest_run_id, topic_id, lifecycle_state,
       prompt_version, provider_name, model_version
from draft_packs
order by created_at desc
limit 20;
```

What success looks like:

- one ingest run row for the request,
- one or more linked `topic_signals`,
- audit rows for:
  - `ingest_run.created`
  - `ingest_run.started`
  - `ingest_run.completed`
- one scoring run row for the ingest run,
- one or more linked `ranked_topics`,
- audit rows for:
  - `scoring_run.created`
  - `scoring_run.started`
  - `scoring_run.completed`
- one generation run row for the scoring run,
- one or more linked `draft_packs` for the selected ranked topics,
- audit rows for:
  - `generation_run.created`
  - `generation_run.started`
  - `generation_run.completed`

If the provider call fails, you should instead see:

- ingest run status `failed`
- a non-null `error_message`
- an `ingest_run.failed` audit event

## Swagger / Docs UI Notes

In development, FastAPI docs are available at:

```text
http://127.0.0.1:8000/docs
```

Use the example request values from this document, not generic placeholder values shown by the UI.

In production, `/docs` is disabled.

## Common Mistakes

### Invalid ingest payload

Bad example:

```json
{"geo":"string","hours":0,"category_id":0,"source":"serpapi_trending_now"}
```

Why it fails:

- `geo` is not a valid 2-letter uppercase code
- `hours` is not a supported window
- `category_id=0` is not a valid optional category

### Missing SerpApi key

If `SERPAPI_API_KEY` is missing, ingest cannot work.

Check:

```bash
grep SERPAPI_API_KEY .env
```

### Health works but ingest fails

That usually means one of these:

- invalid request payload,
- invalid or expired SerpApi key,
- SerpApi returned an error,
- database migrations are behind,
- provider returned an empty or unexpected payload.

## Development Checklist

When testing a new change in this repo, use this order:

1. start dependencies with `make dev-up`
2. apply migrations with `make migrate`
3. start the API with `make run-api`
4. call `GET /health`
5. call `POST /ingest/runs` with a valid payload
6. call `GET /ingest/runs`
7. call `POST /scoring/runs` with a succeeded ingest run id
8. call `GET /scoring/runs`
9. inspect `ingest_runs`, `topic_signals`, `scoring_runs`, `ranked_topics`, and `audit_events` if behavior looks wrong

## Current Limits

This document intentionally describes only the current implemented behavior.

Not implemented yet:

- scheduler-triggered ingest
- generation
- compliance gate
- media assembly
- review flow
- publish/export flow
- queue-backed background execution

When those slices are added, this document should be updated so it remains a truthful operator reference.
