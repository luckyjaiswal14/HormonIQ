#!/usr/bin/env bash
# One-command launcher: ./start.sh   (see scripts/start.py)
set -e
cd "$(dirname "$0")"
PY=$(command -v python3.13 || command -v python3.12 || command -v python3.14 || command -v python3.11 || command -v python3 || command -v python)
exec "$PY" scripts/start.py "$@"
