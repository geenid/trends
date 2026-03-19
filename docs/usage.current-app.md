# Current App Usage

## Purpose

This document explains how to use the app in its current development state.

It is not a description of the full MVP target. It is a practical operator/developer guide for the slices that already exist so you can:

- run the app correctly,
- send valid requests,
- confirm the current behavior,
- spot regressions during development.

## Current Scope

Right now the app exposes two working areas:

- `GET /health`
- `POST /ingest/runs`
- `GET /ingest/runs`
- `POST /scoring/runs`
- `GET /scoring/runs`
- `GET /scoring/runs/{scoring_run_id}/topics`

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
10. write scoring audit events for create/start/completion/failure.

This is still an early ingest-plus-scoring slice. Generation, compliance, review, and publish are not yet wired end-to-end.

## Prerequisites

You need:

- a local `.env` file,
- Postgres running,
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

## How To Confirm Persistence

If you want to verify the slice more deeply, inspect the database directly.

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
