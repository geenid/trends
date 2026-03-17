# man-in-the-middle

Human-in-the-loop trend to content to publish pipeline.

## Structure

- `api/`: FastAPI app and routes
- `core/`: settings and shared runtime configuration
- `db/`: persistence-facing contracts and migrations
- `pipelines/`: pipeline stage modules
- `schemas/`: shared typed models across stages
- `workers/`: background job entrypoints
- `docs/fsd/`: functional specification documents
- `deploy/`: production bootstrap and service artifacts

## Current Status

This repository is scaffolded from the research docs and FSDs. The next implementation step is to wire persistence, queue execution, and one vertical slice from ingest through review.

## First Setup

Development:

```bash
python3 -m venv .venv
./scripts/dev_setup.sh
make dev-up
make migrate
make run-api
```

Production:

```bash
cp .env.production.example .env
./deploy/bootstrap.sh
sudo ./deploy/install_service.sh
```

## Current Vertical Slice

The repo now includes a first persisted slice:

- database scaffolding with SQLAlchemy and Alembic
- local Postgres and Redis via `compose.dev.yml`
- `POST /ingest/runs` to create an idempotent ingest run
- `GET /ingest/runs` to inspect queued runs
- `/health` with database connectivity check
