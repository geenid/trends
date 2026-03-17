PYTHON := ./.venv/bin/python
PIP := ./.venv/bin/pip
UVICORN := ./.venv/bin/uvicorn
ALEMBIC := ./.venv/bin/alembic

.PHONY: install dev-up dev-down migrate run-api lint test

install:
	$(PIP) install --upgrade pip
	$(PIP) install -e ".[dev]"

dev-up:
	docker compose -f compose.dev.yml up -d

dev-down:
	docker compose -f compose.dev.yml down

migrate:
	$(ALEMBIC) upgrade head

run-api:
	$(UVICORN) api.app:app --host 127.0.0.1 --port 8000 --reload

lint:
	./.venv/bin/ruff check .

test:
	./.venv/bin/pytest

