#!/usr/bin/env bash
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

# --- Python (uv + ruff), once there is code ---
if [ -f pyproject.toml ]; then
  step "ruff check";  uv run ruff check .
  step "ruff format"; uv run ruff format --check .
  step "pytest";      uv run pytest -q
fi

printf '\n== all checks passed\n'
