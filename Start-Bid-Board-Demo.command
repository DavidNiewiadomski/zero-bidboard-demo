#!/bin/bash
# Double-click in Finder to start the localhost Bid Board demo (macOS).
cd "$(dirname "$0")"
export PATH="/opt/homebrew/bin:/usr/local/bin:${HOME}/.local/bin:${PATH}"
exec bash ./scripts/mac-run-demo.sh