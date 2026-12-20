#!/usr/bin/env bash
# One paste in Terminal if Start-Bid-Board-Demo.command will not open.
# Usage: cd /path/to/zero-bidboard-preview && bash scripts/mac-first-run.sh
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=mac-lib.sh
source "$ROOT/scripts/mac-lib.sh"

cd "$REPO_ROOT"

echo "Zero Bid Board — Mac first run + start"
echo "Repo: $REPO_ROOT"
echo ""

ensure_brew_stack
ensure_postgres_db
chmod +x "$ROOT/Start-Bid-Board-Demo.command" 2>/dev/null || true
chmod +x "$ROOT/scripts/mac-run-demo.sh" 2>/dev/null || true

exec bash "$ROOT/scripts/mac-run-demo.sh"