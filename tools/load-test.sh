#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# The load test and footprint measurement (#31, D-0104, D-0110; public pages #136, D-0195). Starts a box limited to
# the minimum server (a Docker-in-Docker container with LOAD_CPUS and LOAD_MEMORY, no swap), runs deploy/compose in it
# with the image, fills it with demo members, waits for the background jobs the demo left, then runs Locust from
# outside the box (loadtest/locustfile.py) and samples memory and CPU. Results go to OUT: Locust's CSV and HTML, stats samples, footprint at rest and under load, summary.txt.
#
# Usage: tools/load-test.sh [IMAGE]        (default open-ams:dev; build it with: docker build -t open-ams:dev .)
# Settings (environment): LOAD_CPUS (2), LOAD_MEMORY (4g), LOAD_MEMBERS (10000 demo members), LOAD_LOGINS_PER_HOUR
# (4000: a fifth of D-0104's 20,000 a day), LOAD_SITE_VISITS_PER_HOUR (4000 website visits, about 4 pages each;
# 0 leaves the website off), LOAD_STAFF_USERS (10), LOAD_DURATION (10m, after the ramp),
# LOAD_WEB_CONCURRENCY (gunicorn processes, the image's default 3), LOAD_PORT (8443), OUT
# (/tmp/open-ams-load/<time>), LOAD_KEEP=1 keeps the box afterwards. Needs Docker that can run a privileged container.
set -euo pipefail
cd "$(dirname "$0")/.."
image=${1:-open-ams:dev}
cpus=${LOAD_CPUS:-2}
memory=${LOAD_MEMORY:-4g}
members=${LOAD_MEMBERS:-10000}
per_hour=${LOAD_LOGINS_PER_HOUR:-4000}
site_per_hour=${LOAD_SITE_VISITS_PER_HOUR:-4000}
staff=${LOAD_STAFF_USERS:-10}
duration=${LOAD_DURATION:-10m}
port=${LOAD_PORT:-8443}
out=${OUT:-/tmp/open-ams-load/$(date -u +%Y%m%dT%H%M%SZ)}
journey=60  # seconds between one member user's visits (LOADTEST_JOURNEY_SECONDS)
box=open-ams-load
locust_version=2.47.0
mkdir -p "$out"
progress() { echo "##progress step=$1/7 label=$2"; }

inbox() { docker exec -i "$box" "$@"; }
compose() { docker exec -i -w /srv/compose "$box" docker compose -p load "$@"; }

# shellcheck disable=SC2329  # called by the trap
cleanup() {
  compose logs --no-color > "$out/compose.log" 2>&1 || true
  if [ "${LOAD_KEEP:-}" != 1 ]; then
    docker rm -f "$box" > /dev/null 2>&1 || true
    docker volume rm "$box-docker" > /dev/null 2>&1 || true
  fi
}
trap cleanup EXIT

progress 1 "start the box ($cpus CPUs, $memory)"
docker rm -f "$box" > /dev/null 2>&1 || true
docker run -d --privileged --name "$box" --cpus "$cpus" --memory "$memory" --memory-swap "$memory" \
  -p "127.0.0.1:$port:443" -v "$box-docker:/var/lib/docker" -e DOCKER_TLS_CERTDIR= docker:29-dind > /dev/null
until inbox docker info > /dev/null 2>&1; do sleep 1; done

progress 2 "load images"
docker image inspect postgres:18 caddy:2 > /dev/null 2>&1 || { docker pull -q postgres:18; docker pull -q caddy:2; }
docker save "$image" postgres:18 caddy:2 | inbox docker load -q
docker cp deploy/compose "$box:/srv/compose"
# Caddy replaces X-Forwarded-For from clients it does not trust; in the box it trusts Locust (a private address), so
# each visit's invented address reaches the app behind it as the client's (OPEN_AMS_TRUSTED_PROXY_COUNT=2 below).
inbox sh -c 'printf "{\n\tservers {\n\t\ttrusted_proxies static private_ranges\n\t}\n}\n\n" |
  cat - /srv/compose/Caddyfile > /tmp/Caddyfile && mv /tmp/Caddyfile /srv/compose/Caddyfile'
password=$(openssl rand -hex 16)
sed -e "s|^OPEN_AMS_IMAGE=.*|OPEN_AMS_IMAGE=$image|" -e 's/^COMPOSE_PROFILES=.*/COMPOSE_PROFILES=db/' \
    -e 's/ams\.example\.org/localhost/g' -e "s|^OPEN_AMS_BASE_URL=.*|OPEN_AMS_BASE_URL=https://localhost:$port|" \
    -e "s/^POSTGRES_PASSWORD=.*/POSTGRES_PASSWORD=$(openssl rand -hex 16)/" \
    -e "s/^SECRET_KEY=.*/SECRET_KEY=$(openssl rand -hex 32)/" -e 's/^EMAIL_BACKEND=.*/EMAIL_BACKEND=console/' \
    -e 's/^OPEN_AMS_BACKUP_CHECK=.*/OPEN_AMS_BACKUP_CHECK=false/' deploy/compose/env.example |
  inbox sh -c 'cat > /srv/compose/.env'
{
  echo "OPEN_AMS_TRUSTED_PROXY_COUNT=2"  # Locust's X-Forwarded-For stands for each member's own address
  [ "$site_per_hour" -gt 0 ] && echo "OPEN_AMS_WEBSITE=true"
  [ -n "${LOAD_WEB_CONCURRENCY:-}" ] && echo "WEB_CONCURRENCY=$LOAD_WEB_CONCURRENCY"
  true
} | inbox sh -c 'cat >> /srv/compose/.env'
inbox touch /srv/compose/backup.env

progress 3 "start the install"
compose up -d --wait --quiet-pull > /dev/null

progress 4 "demo data ($members members) and load-test logins"
compose exec -T web django-admin demo_data --members "$members" > "$out/demo_data.txt"
# As the install guide says: name the demo association, so current memberships count (the portal directory and
# members-only pages admit only members of this association).
grep '^OPEN_AMS_ASSOCIATION=' "$out/demo_data.txt" | inbox sh -c 'cat >> /srv/compose/.env'
compose up -d --wait --quiet-pull > /dev/null
compose exec -T -e LOADTEST_PASSWORD="$password" -e LOADTEST_STAFF="$staff" web \
  django-admin shell --no-imports < loadtest/prepare.py > "$out/data.json"
# The demo leaves background jobs (requirement statuses, report runs) for the worker: measure only once they are done.
due="SELECT count(*) FROM procrastinate_jobs WHERE status = 'doing' OR (status = 'todo' AND (scheduled_at IS NULL
  OR scheduled_at <= now()))"
for _ in $(seq 240); do  # at most 20 minutes
  [ "$(compose exec -T db psql -U open_ams -d open_ams -Atc "$due")" = 0 ] && break
  sleep 5
done
compose exec -T db psql -U open_ams -d open_ams -c "VACUUM ANALYZE" > /dev/null

sample() {  # one line per container inside the box, then the box itself as the minimum server sees it
  inbox docker stats --no-stream --format '{{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}'
  docker stats --no-stream --format 'BOX {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.MemPerc}}' "$box"
}
progress 5 "footprint at rest"
sample > "$out/footprint-rest.txt"
compose exec -T db psql -U open_ams -d open_ams -Atc "SELECT pg_size_pretty(pg_database_size('open_ams'))" \
  > "$out/database-size.txt"

member_users=$(( (per_hour * journey + 3599) / 3600 ))
visitor_users=$(( (site_per_hour * journey + 3599) / 3600 ))
progress 6 "Locust: $member_users member users ($per_hour visits an hour), $visitor_users website visitors\
 ($site_per_hour visits an hour), $staff staff users, $duration"
(
  while :; do echo "## $(date -u +%T)"; sample; sleep 15; done
) > "$out/stats.log" 2>&1 &
sampler=$!
LOADTEST_DATA="$out/data.json" LOADTEST_PASSWORD="$password" LOADTEST_JOURNEY_SECONDS=$journey \
LOADTEST_MEMBER_USERS=$member_users LOADTEST_STAFF_USERS=$staff LOADTEST_VISITOR_USERS=$visitor_users \
  uv run --no-project --quiet --with "locust==$locust_version" locust -f loadtest/locustfile.py --headless \
  --host "https://localhost:$port" -u $((member_users + visitor_users + staff)) -r 4 --run-time "$duration" \
  --csv "$out/locust" --html "$out/report.html" --only-summary > "$out/locust.txt" 2>&1 || true
kill "$sampler" 2> /dev/null || true

progress 7 "footprint after the run, summary"
sample > "$out/footprint-after.txt"
{
  echo "open-ams load test, $(date -u +%F) image $image: box $cpus CPUs $memory; $members members;"
  echo "$member_users member users ($per_hour visits an hour), $visitor_users website visitors ($site_per_hour"
  echo "visits an hour), $staff staff users, $duration"
  echo
  echo "== Requests (ms; the target: 95% of pages under 500 ms)"
  column -s, -t < <(cut -d, -f2,3,4,10,12,17,19,22 "$out/locust_stats.csv")
  echo
  echo "== Failures"
  cat "$out/locust_failures.csv"
  echo
  echo "== Memory at rest"; cat "$out/footprint-rest.txt"
  echo "== Database size"; cat "$out/database-size.txt"
  echo "== Box memory, highest sample under load (Docker's figure: without the file cache)"
  grep '^BOX open-ams-load' "$out/stats.log" | sort -t$'\t' -k4 -n | tail -1
  echo "== Box CPU (samples under load)"
  grep '^BOX open-ams-load' "$out/stats.log" | cut -f2 | tr '\n' ' '; echo
  echo "== Memory after the run"; cat "$out/footprint-after.txt"
} > "$out/summary.txt"
cat "$out/summary.txt"
echo "results in $out"
