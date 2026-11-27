#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# The local gate: run before finishing any change. Stops at the first failing step.
set -euo pipefail
cd "$(dirname "$0")/.."

step() { printf '\n== %s\n' "$1"; }

# --- Docs: every relative markdown link points at a file that exists ---
step "doc links"
fail=0
while IFS= read -r f; do
  dir=$(dirname "$f")
  while IFS= read -r target; do
    target=${target%%#*}
    [ -z "$target" ] && continue
    case "$target" in http*|mailto:*) continue ;; esac
    if [ ! -e "$dir/$target" ]; then echo "broken link in $f: $target"; fail=1; fi
  done < <(grep -oE '\]\([^)]+\)' "$f" | sed -E 's/^\]\((.*)\)$/\1/')
done < <(git ls-files --cached --others --exclude-standard '*.md')
[ "$fail" -eq 0 ]

# --- Licence headers (D-0116). reuse misses ignored files inside untracked folders: stage new folders first. ---
step "reuse lint"; uv run reuse lint --quiet || uv run reuse lint

# --- Python ---
# Defaults match compose.dev.yaml; CI and other machines set their own. Every layer is on so its migrations are checked.
export DATABASE_URL="${DATABASE_URL:-postgres://open_ams:open_ams@localhost:${OPEN_AMS_DB_PORT:-5432}/open_ams}"
export SECRET_KEY="${SECRET_KEY:-check-only-not-secret}"
export OPEN_AMS_LAYERS="${OPEN_AMS_LAYERS:-open_ams_realtor}"

step "ruff check";     uv run ruff check .
step "ruff format";    uv run ruff format --check .
step "import-linter";  uv run lint-imports
step "database"
if ! uv run python manage.py shell --no-imports -c "from django.db import connection; connection.ensure_connection()" 2>/dev/null; then
  echo "no PostgreSQL at DATABASE_URL; start the local one with: docker compose -f compose.dev.yaml up -d --wait"
  exit 1
fi
step "migrations";     uv run python manage.py makemigrations --check --dry-run
step "pytest";         uv run pytest -q

printf '\n== all checks passed\n'
