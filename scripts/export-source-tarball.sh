#!/usr/bin/env bash
# Pack the repo for David's Mac (no node_modules / .venv). Output at repo root.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT="${ROOT}/zero-bidboard-preview.tar.gz"
cd "$ROOT"
tar -czf "$OUT" \
  --exclude='./apps/bidboard-ui/node_modules' \
  --exclude='./services/bidding/.venv' \
  --exclude='./.git' \
  --exclude='**/__pycache__' \
  --exclude='**/.pytest_cache' \
  --exclude='./zero-bidboard-preview.tar.gz' \
  .
echo "Wrote $OUT ($(du -h "$OUT" | cut -f1))"