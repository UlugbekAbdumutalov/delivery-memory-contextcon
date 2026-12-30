#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")/.."
"${PYTHON:-python3}" -m venv .venv
.venv/bin/python -m pip install -r apps/api/requirements.txt
npm ci
if [ ! -f .env ]; then
  .venv/bin/python -c 'from pathlib import Path; import secrets; p=Path(".env.example").read_text(); Path(".env").write_text(p.replace("replace-with-a-long-random-local-value",secrets.token_urlsafe(48)))'
fi
printf '%s\n' 'Set DATABASE_URL in .env, then run npm run db:migrate and npm run db:seed-demo.'
