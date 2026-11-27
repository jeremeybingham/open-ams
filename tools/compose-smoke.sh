#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Runs deploy/compose with an image on https://localhost, checks it answers, then removes it and its volumes.
# Usage: tools/compose-smoke.sh [IMAGE]   (default open-ams:dev; build it with: docker build -t open-ams:dev .)
# Needs ports 80 and 443 free. Uses its own project name, so it never touches another open-ams install.
set -euo pipefail
cd "$(dirname "$0")/../deploy/compose"
image=${1:-open-ams:dev}
project=open-ams-smoke
[ -e .env ] && { echo "deploy/compose/.env exists; move it away first (this script writes its own)"; exit 1; }

# shellcheck disable=SC2329  # called by the trap
cleanup() {
  docker compose -p "$project" logs --no-color > "${TMPDIR:-/tmp}/open-ams-smoke.log" 2>&1 || true
  docker compose -p "$project" down -v --remove-orphans > /dev/null 2>&1 || true
  rm -f .env
}
trap cleanup EXIT

sed -e "s|^OPEN_AMS_IMAGE=.*|OPEN_AMS_IMAGE=$image|" -e 's/ams\.example\.org/localhost/g' \
    -e "s/^POSTGRES_PASSWORD=.*/POSTGRES_PASSWORD=$(openssl rand -hex 16)/" \
    -e "s/^SECRET_KEY=.*/SECRET_KEY=$(openssl rand -hex 32)/" -e 's/^EMAIL_BACKEND=.*/EMAIL_BACKEND=console/' \
    env.example > .env
echo "OPEN_AMS_METRICS_TOKEN=smoke" >> .env

docker compose -p "$project" up -d --wait --quiet-pull
fail=0
check() { if [ "$2" = "$3" ]; then echo "ok   $1"; else echo "FAIL $1: got '$2', want '$3'"; fail=1; fi; }
check "/readyz" "$(curl -sk https://localhost/readyz)" '{"status": "ok"}'
check "HTTP goes to HTTPS" "$(curl -s -o /dev/null -w '%{http_code}' http://localhost/portal/)" 308
check "portal asks for a login" "$(curl -sk -o /dev/null -w '%{redirect_url}' https://localhost/portal/)" \
  "https://localhost/accounts/login/?next=/portal/"
check "HSTS (HTTPS seen through the proxy)" \
  "$(curl -skI https://localhost/accounts/login/ | grep -ci '^strict-transport-security')" 1
css=$(curl -sk https://localhost/accounts/login/ | grep -o '/static/[^"]*\.[0-9a-f]\{12\}\.css' | head -1)
check "hashed static file is served" "$(curl -sk -o /dev/null -w '%{http_code}' "https://localhost$css")" 200
check "/metrics with the token" "$(curl -sk -H 'Authorization: Bearer smoke' https://localhost/metrics |
  grep -q '^open_ams_http_requests_total' && echo yes)" yes
check "original uploads are not served" "$(curl -sk -o /dev/null -w '%{http_code}' https://localhost/media/original_images/x.jpg)" 404
check "worker is running" "$(docker compose -p "$project" ps --status running --services | grep -c '^worker$')" 1
exit "$fail"
