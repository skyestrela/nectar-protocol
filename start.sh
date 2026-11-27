#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
echo "Starting NECTAR Protocol ($NCTR)..."
if ! python3 -c "import flask, google.genai, dotenv" 2>/dev/null; then
  echo "Installing required Python packages..."
  pip3 install -r requirements.txt
fi
python3 app.py
