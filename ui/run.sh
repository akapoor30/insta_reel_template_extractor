#!/bin/sh
# Start the studio at http://127.0.0.1:8000
set -e
cd "$(dirname "$0")/frontend"
[ -d node_modules ] || npm ci
npm run build
cd ../backend
if [ ! -d .venv ]; then
  python3 -m venv .venv
  .venv/bin/pip install -r requirements.txt
fi
exec .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
