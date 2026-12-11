#!/usr/bin/env bash
# One-command QA (rc3). Thin wrapper around the cross-platform Python entry point.
# Usage: scripts/qa/run_all.sh [--browser]     (Windows: python scripts\qa\run_all.py [--browser])
set -euo pipefail
cd "$(dirname "$0")/../.."
exec "${PYTHON:-python3}" scripts/qa/run_all.py "$@"
