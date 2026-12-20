#!/usr/bin/env bash
# Shared helpers for macOS demo launch (non-coder path).
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BIDDING="$REPO_ROOT/services/bidding"
UI="$REPO_ROOT/apps/bidboard-ui"

export PATH="${HOME}/.local/bin:/opt/homebrew/bin:/usr/local/bin:${PATH}"
export ENVIRONMENT="${ENVIRONMENT:-local}"
export JWT_SECRET="${JWT_SECRET:-local-dev-only-change-me}"
export JWT_AUDIENCE="${JWT_AUDIENCE:-bidding-local}"
export DATABASE_URL="${DATABASE_URL:-postgresql://bidding:bidding@localhost:5432/bidding}"
export REDIS_URL="${REDIS_URL:-redis://localhost:6379/0}"

mac_notify() {
  local title="$1"
  local message="$2"
  if command -v osascript >/dev/null 2>&1; then
    osascript -e "display dialog \"$message\" with title \"$title\" buttons {\"OK\"} default button \"OK\" with icon note" >/dev/null 2>&1 \
      || true
  fi
  echo "[$title] $message"
}

require_cmd() {
  local name="$1"
  local hint="$2"
  if ! command -v "$name" >/dev/null 2>&1; then
    mac_notify "Missing: $name" "$hint"
    exit 1
  fi
}

ensure_brew_stack() {
  if ! command -v brew >/dev/null 2>&1; then
    mac_notify "Homebrew required" "Install Homebrew from https://brew.sh then run this again."
    exit 1
  fi
  for pkg in postgresql@16 redis node@22; do
    if ! brew list "$pkg" >/dev/null 2>&1; then
      echo "==> Installing $pkg (first run may take a few minutes)..."
      brew install "$pkg"
    fi
  done
  brew services start postgresql@16 2>/dev/null || brew services start postgresql 2>/dev/null || true
  brew services start redis 2>/dev/null || true
  if ! command -v uv >/dev/null 2>&1; then
    echo "==> Installing uv..."
    curl -LsSf https://astral.sh/uv/install.sh | sh
    export PATH="${HOME}/.local/bin:${PATH}"
  fi
  require_cmd node "Run: brew install node@22"
  require_cmd uv "Run: curl -LsSf https://astral.sh/uv/install.sh | sh"
}

ensure_postgres_db() {
  export PATH="/opt/homebrew/opt/postgresql@16/bin:/usr/local/opt/postgresql@16/bin:${PATH}"
  for _ in $(seq 1 20); do
    if pg_isready -h localhost -p 5432 >/dev/null 2>&1; then
      break
    fi
    sleep 1
  done
  if ! pg_isready -h localhost -p 5432 >/dev/null 2>&1; then
    mac_notify "Postgres not running" "Start it: brew services start postgresql@16"
    exit 1
  fi
  if ! redis-cli ping >/dev/null 2>&1; then
    mac_notify "Redis not running" "Start it: brew services start redis"
    exit 1
  fi
  createuser -s bidding 2>/dev/null || true
  createdb -O bidding bidding 2>/dev/null || true
  psql -d postgres -v ON_ERROR_STOP=0 -c "ALTER USER bidding WITH PASSWORD 'bidding';" >/dev/null 2>&1 || true
}

free_port() {
  local port="$1"
  if command -v lsof >/dev/null 2>&1; then
    local pids
    pids="$(lsof -ti ":$port" 2>/dev/null || true)"
    if [[ -n "$pids" ]]; then
      kill $pids 2>/dev/null || true
      sleep 1
    fi
  fi
}

wait_url() {
  local url="$1"
  local label="$2"
  for _ in $(seq 1 60); do
    if curl -sf "$url" >/dev/null 2>&1; then
      echo "==> $label OK"
      return 0
    fi
    sleep 1
  done
  mac_notify "Timeout" "$label did not respond: $url"
  return 1
}