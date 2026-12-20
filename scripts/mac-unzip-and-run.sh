#!/usr/bin/env bash
# After downloading main.zip from GitHub (no git). Run from inside the unzipped folder.
set -euo pipefail
DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$DIR"
chmod +x Start-Bid-Board-Demo.command scripts/*.sh 2>/dev/null || true
exec bash "$DIR/scripts/mac-first-run.sh"