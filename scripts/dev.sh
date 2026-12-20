#!/usr/bin/env bash
# One-command local preview: deps → DB → API + UI (see docs/bidboard/PREVIEW.md)
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BIDDING="$ROOT/services/bidding"
UI="$ROOT/apps/bidboard-ui"
export PATH="${HOME}/.local/bin:${PATH}"

export ENVIRONMENT="${ENVIRONMENT:-local}"
export JWT_SECRET="${JWT_SECRET:-local-dev-only-change-me}"
export JWT_AUDIENCE="${JWT_AUDIENCE:-bidding-local}"
export DATABASE_URL="${DATABASE_URL:-postgresql://bidding:bidding@localhost:5432/bidding}"
export REDIS_URL="${REDIS_URL:-redis://localhost:6379/0}"

COMPOSE_FILE="$BIDDING/docker-compose.yml"
USE_DOCKER=0
if command -v docker >/dev/null 2>&1 && docker compose version >/dev/null 2>&1; then
  USE_DOCKER=1
fi

start_deps() {
  if [[ "$USE_DOCKER" -eq 1 ]]; then
    echo "==> Starting Docker services (postgres, redis, mocks, localstack/minio via compose)..."
    docker compose -f "$COMPOSE_FILE" up -d postgres redis minio mailhog mock-origin mock-bedrock mock-fz localstack
    echo "Waiting for Postgres..."
    for _ in $(seq 1 30); do
      if docker compose -f "$COMPOSE_FILE" exec -T postgres pg_isready -U bidding -d bidding >/dev/null 2>&1; then
        break
      fi
      sleep 1
    done
  else
    echo "==> Docker not available; using system Postgres/Redis on localhost."
    if ! pg_isready -h localhost -p 5432 >/dev/null 2>&1; then
      echo "ERROR: Postgres not accepting connections on localhost:5432" >&2
      exit 1
    fi
    if ! redis-cli ping >/dev/null 2>&1; then
      echo "ERROR: Redis not responding on localhost:6379" >&2
      exit 1
    fi
  fi
}

setup_db() {
  echo "==> Bootstrapping database + dev tenant schema..."
  (cd "$BIDDING" && uv sync --all-extras --frozen 2>/dev/null || uv sync --all-extras)
  (cd "$BIDDING" && uv run python scripts/preview_dev_setup.py)
  (cd "$BIDDING" && uv run python scripts/seed_preview_data.py)
  echo "==> Seeding demo tenants (Delta / Keystone)..."
  (cd "$BIDDING" && uv run python scripts/seed_demo_tenants.py)
}

setup_ui() {
  echo "==> Installing UI dependencies..."
  (cd "$UI" && npm install)
}

free_port() {
  local port="$1"
  if command -v lsof >/dev/null 2>&1; then
    local pids
    pids="$(lsof -ti ":$port" 2>/dev/null || true)"
    if [[ -n "$pids" ]]; then
      echo "==> Stopping process(es) on port $port: $pids"
      kill $pids 2>/dev/null || true
      sleep 1
    fi
  fi
}

start_servers() {
  echo "==> Starting API on 0.0.0.0:8000 and UI on 0.0.0.0:5173 ..."
  SESSION_API="bidboard-preview-api"
  SESSION_UI="bidboard-preview-ui"
  TMUX=(tmux -f /exec-daemon/tmux.portal.conf)
  free_port 8000
  free_port 5173
  "${TMUX[@]}" kill-session -t "=$SESSION_API" 2>/dev/null || true
  "${TMUX[@]}" kill-session -t "=$SESSION_UI" 2>/dev/null || true
  "${TMUX[@]}" new-session -d -s "$SESSION_API" -c "$BIDDING" -- "${SHELL:-bash}" -l
  "${TMUX[@]}" new-session -d -s "$SESSION_UI" -c "$UI" -- "${SHELL:-bash}" -l
  API_ENV="export PATH=\"\$HOME/.local/bin:\$PATH\"; export ENVIRONMENT=\"$ENVIRONMENT\"; export JWT_SECRET=\"$JWT_SECRET\"; export JWT_AUDIENCE=\"$JWT_AUDIENCE\"; export DATABASE_URL=\"$DATABASE_URL\"; export REDIS_URL=\"$REDIS_URL\""
  "${TMUX[@]}" send-keys -t "$SESSION_API:0.0" "$API_ENV; uv run uvicorn app.main:app --host 0.0.0.0 --port 8000" C-m
  "${TMUX[@]}" send-keys -t "$SESSION_UI:0.0" "npm run dev" C-m
  echo "==> Waiting for API..."
  for _ in $(seq 1 30); do
    if curl -sf "http://127.0.0.1:8000/health/live" >/dev/null 2>&1; then
      break
    fi
    sleep 1
  done
  if ! curl -sf "http://127.0.0.1:8000/health/live" >/dev/null 2>&1; then
    echo "ERROR: API did not start on :8000 (check tmux session $SESSION_API)" >&2
    exit 1
  fi
  echo "==> Waiting for UI..."
  for _ in $(seq 1 30); do
    if curl -sf "http://127.0.0.1:5173/fz-bidboard/" >/dev/null 2>&1; then
      break
    fi
    sleep 1
  done
  echo ""
  echo "Preview ready:"
  echo "  API:  http://localhost:8000/health/live"
  echo "  UI:   http://localhost:5173/fz-bidboard/  (trailing slash required)"
  echo "  Demo: open UI → Delta Mechanical or Keystone Builders"
  echo "  Logs: tmux attach -t $SESSION_API  |  tmux attach -t $SESSION_UI"
}

case "${1:-up}" in
  deps) start_deps ;;
  db) setup_db ;;
  ui-deps) setup_ui ;;
  api)
    cd "$BIDDING" && uv run uvicorn app.main:app --host 0.0.0.0 --port 8000
    ;;
  ui)
    cd "$UI" && npm run dev
    ;;
  up)
    start_deps
    setup_db
    setup_ui
    start_servers
  ;;
  *)
    echo "Usage: $0 [up|deps|db|ui-deps|api|ui]" >&2
    exit 1
    ;;
esac