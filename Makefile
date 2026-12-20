.PHONY: dev dev-deps dev-db dev-up preview seed test-api help

help:
	@echo "Targets:"
	@echo "  make dev       - Full local preview (deps, DB, API+UI servers)"
	@echo "  make dev-deps  - Docker postgres/redis/mocks only"
	@echo "  make dev-db    - Migrate dev tenant + seed preview data"
	@echo "  make seed      - Seed demo tenants (Delta, Keystone, iso fixtures)"
	@echo "  make test-api  - Run bidding service pytest"

dev:
	@bash scripts/dev.sh up

dev-deps:
	@bash scripts/dev.sh deps

dev-db:
	@bash scripts/dev.sh db

seed:
	@cd services/bidding && uv run python scripts/bootstrap_database.py
	@cd services/bidding && uv run python scripts/seed_demo_tenants.py

preview: dev

demo: dev-deps dev-db seed
	@echo "Run: make dev  (starts API+UI) after demo DB+seed"

test-api:
	@cd services/bidding && uv run pytest -q