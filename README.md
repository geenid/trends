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
- `OPERATIONS.md`: live deployment runbook and recovery commands

## Current Status

This repository is scaffolded from the research docs and FSDs. The current implemented slice runs from ingest through review with persisted lineage and audit events. The next implementation step is to extend that path through media assembly and publishing.

For the practical "how do I use the app as it exists today?" guide, see [docs/usage.current-app.md](docs/usage.current-app.md).

For the target-state "how should the completed MVP app be used?" guide, see [docs/usage.completed-app.md](docs/usage.completed-app.md).

## First Setup

Development:

```bash
python3 -m venv .venv
./scripts/dev_setup.sh
make dev-up
make migrate
make run-api
```

Development checks:

```bash
curl http://127.0.0.1:8000/health
curl http://127.0.0.1:8000/ingest/runs
```

Database GUI in development:

```text
http://127.0.0.1:8080
```

Adminer login values with `make dev-up`:

- system: `PostgreSQL`
- server: `postgres`
- username: `postgres`
- password: `postgres`
- database: `man_in_the_middle`

Production:

```bash
cp .env.production.example .env
./deploy/bootstrap.sh
./.venv/bin/alembic upgrade head
sudo ./deploy/install_service.sh
sudo systemctl enable --now mitm.service
```

## Repeatable Workflows

Development from a fresh clone:

```bash
git clone <repo-url>
cd man-in-the-middle
python3 -m venv .venv
./scripts/dev_setup.sh
make dev-up
make migrate
make run-api
```

Development day-to-day:

```bash
cd /home/dennis/repos/man-in-the-middle
make dev-up
make migrate
make run-api
```

Production first setup on the VPS:

```bash
git clone <repo-url> /var/www/vhosts/codeandcranks.com/trends.codeandcranks.com
cd /var/www/vhosts/codeandcranks.com/trends.codeandcranks.com
cp .env.production.example .env
./deploy/bootstrap.sh
./.venv/bin/alembic upgrade head
sudo ./deploy/install_service.sh
sudo systemctl enable --now mitm.service
curl http://127.0.0.1:8000/health
```

Production update after code changes:

```bash
cd /var/www/vhosts/codeandcranks.com/trends.codeandcranks.com
git pull
./.venv/bin/pip install -e .
./.venv/bin/alembic upgrade head
./deploy/restart.sh
curl http://127.0.0.1:8000/health
```

If dependencies changed, prefer:

```bash
./deploy/bootstrap.sh
./.venv/bin/alembic upgrade head
./deploy/restart.sh
```

## Production Notes

- The app is intended to run behind Plesk on a subdomain.
- Uvicorn should bind to `127.0.0.1:8000`, not a public interface.
- Plesk/nginx/Apache handle the public hostname and TLS.
- Current live hostname: `https://trends.codeandcranks.com`
- Current live app path: `/var/www/vhosts/codeandcranks.com/trends.codeandcranks.com`
- Current live service user: `codeandcranks.com_685axeiccss`
- The current app returns `404` on `/` by design. Use `/health` for smoke tests.
- In `prod`, FastAPI docs are disabled, so `/docs` is not the public health check.
- `.env` must exist on the server and must not be committed.
- If ownership issues appear in Plesk, ensure the app directory is owned by the domain system user, not `root`.
- On the current Plesk host, nginx fronts Apache by default. Keep custom nginx directives empty unless there is a specific reason to change them.

## Current Vertical Slice

The repo now includes a first persisted slice:

- database scaffolding with SQLAlchemy and Alembic
- local Postgres and Redis via `compose.dev.yml`
- `POST /ingest/runs` to create or reuse an idempotent ingest run, fetch SerpApi Trending Now results, and persist `TopicSignal` rows
- `GET /ingest/runs` to inspect recent runs
- `POST /scoring/runs` to create or reuse an idempotent scoring run for a succeeded ingest run and persist ranked topics
- `GET /scoring/runs` and `GET /scoring/runs/{scoring_run_id}/topics` to inspect scoring output
- `POST /generation/runs` to create or reuse an idempotent generation run for a succeeded scoring run and persist draft packs for selected topics
- `GET /generation/runs` and `GET /generation/runs/{generation_run_id}/drafts` to inspect generated draft packs
- `POST /compliance/runs` and `GET /compliance/runs/{compliance_run_id}/decisions` to persist compliance outcomes for each draft pack
- `GET /review/candidates/{compliance_run_id}` and `POST /review/decisions` to enforce explicit human approval before a draft can reach `REVIEWED`
- `/health` with database connectivity check
