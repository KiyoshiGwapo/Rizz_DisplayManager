#!/usr/bin/env bash
# Create the virtualenv if missing, install requirements, start Display Manager.
set -e
cd "$(dirname "$0")"
if [ ! -d .venv ]; then
    python3 -m venv .venv
fi
.venv/bin/python -m pip install -r requirements.txt
exec .venv/bin/python main.py "$@"
