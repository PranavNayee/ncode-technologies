#!/usr/bin/env bash
# Launch NCode Technologies Social Media Manager Command Center Dashboard
# Usage: ./start_dashboard.sh

if [ -f "/opt/homebrew/opt/python@3.12/bin/python3.12" ]; then
    PY="/opt/homebrew/opt/python@3.12/bin/python3.12"
else
    PY="python3"
fi

export PYTHONPATH=".venv/lib/python3.12/site-packages:."

echo "🚀 Starting NCode Technologies Social Media Manager Command Center..."
$PY dashboard_server.py
