RUFF_VERSION ?= 0.8.4

.PHONY: sync lint test test-integration migration-lint up down

sync:
	uv sync --frozen --all-extras

lint:
	uv run ruff check app tests
	uv run ruff format --check app tests

test:
	uv run pytest -q -m "not integration"

test-integration:
	uv run pytest -q -m integration

migration-lint:
	uv run python scripts/lint_migrations.py

up:
	docker compose up -d postgres redis

down:
	docker compose down -v

db-bootstrap:
	uv run python scripts/bootstrap_database.py

db-migrate:
	uv run python scripts/migrate_tenant.py --schema $(TENANT_SCHEMA)