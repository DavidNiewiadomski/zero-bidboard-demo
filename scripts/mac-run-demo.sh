#!/usr/bin/env bash
# macOS demo launcher (double-click via Start-Bid-Board-Demo.command). No tmux required.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=mac-lib.sh
source "$ROOT/scripts/mac-lib.sh"

cd "$REPO_ROOT"

API_PID=""
UI_PID=""

cleanup() {
  echo ""
  echo "Stopping preview servers..."
  [[ -n "$API_PID" ]] && kill "$API_PID" 2>/dev/null || true
  [[ -n "$UI_PID" ]] && kill "$UI_PID" 2>/dev/null || true
  free_port 8000
  free_port 5173
}
if [[ "${BIDBOARD_USE_TMUX:-}" != "1" ]]; then
  trap cleanup EXIT INT TERM
fi

echo "=============================================="
echo "  Zero Bid Board — local demo"
echo "  Leave this window open while you use the app."
echo "=============================================="

mac_notify "Bid Board demo" "Setting up… first run can take several minutes."

ensure_brew_stack
ensure_postgres_db

if command -v tmux >/dev/null 2>&1 && [[ "${BIDBOARD_USE_TMUX:-}" == "1" ]]; then
  make demo
  make dev
  wait_url "http://127.0.0.1:8000/health/live" "API"
  wait_url "http://127.0.0.1:5173/fz-bidboard/" "UI"
else
  echo "==> Preparing database and demo data (make demo)..."
  make demo
  echo "==> Installing API + UI dependencies..."
  (cd "$BIDDING" && uv sync --all-extras)
  (cd "$UI" && npm install)
  free_port 8000
  free_port 5173
  echo "==> Starting API on :8000..."
  (cd "$BIDDING" && uv run uvicorn app.main:app --host 127.0.0.1 --port 8000) &
  API_PID=$!
  echo "==> Starting UI on :5173..."
  (cd "$UI" && npm run dev -- --host 127.0.0.1) &
  UI_PID=$!
  wait_url "http://127.0.0.1:8000/health/live" "API"
  wait_url "http://127.0.0.1:5173/fz-bidboard/" "UI"
fi

PREVIEW_URL="http://localhost:5173/fz-bidboard/"
echo ""
echo "Opening $PREVIEW_URL"
open "$PREVIEW_URL" 2>/dev/null || mac_notify "Open in browser" "Go to: $PREVIEW_URL"

echo ""
echo "✓ Demo is running."
echo "  URL: $PREVIEW_URL"
echo "  Choose Delta Mechanical or Keystone on the welcome screen."
echo ""
echo "Leave this Terminal window open. Press Ctrl+C here to stop the demo."
mac_notify "Bid Board is ready" "Browser should open. If not, use: $PREVIEW_URL"

if [[ -n "$API_PID" ]]; then
  while kill -0 "$API_PID" 2>/dev/null; do
    sleep 5
  done
  echo "API process exited." >&2
  exit 1
fi

# tmux mode: servers run in background sessions
while true; do sleep 3600; done