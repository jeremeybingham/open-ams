#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Runs deploy/compose with an image on https://localhost, checks it answers, makes a backup and restores it (a test
# restore, then a live one), then removes it and its volumes. Backups go to a folder in the backup service's volume.
# Email goes to the demo profile's mail catcher (#104), set as in env.example's demo block; it relays one address to
# "upstream", a second Mailpit standing in for a real SMTP server.
# Usage: tools/compose-smoke.sh [IMAGE [BACKUP_IMAGE]]   (defaults open-ams:dev and open-ams-backup:local; build them
# with: docker build -t open-ams:dev .   and   docker build -t open-ams-backup:local deploy/compose/backup)
# Needs ports 80, 443, 8025 and 8026 free. Uses its own project name, so it never touches another open-ams install.
set -euo pipefail
cd "$(dirname "$0")/../deploy/compose"
image=${1:-open-ams:dev}
backup_image=${2:-open-ams-backup:local}
project=open-ams-smoke
for f in .env backup.env mailpit.env; do
  [ -e "$f" ] && { echo "deploy/compose/$f exists; move it away first (this script writes its own)"; exit 1; }
done
key=$(mktemp)
override=$(mktemp --suffix=.yaml)
compose() { docker compose -p "$project" -f compose.yaml -f "$override" "$@"; }

# shellcheck disable=SC2329  # called by the trap
cleanup() {
  compose logs --no-color > "${TMPDIR:-/tmp}/open-ams-smoke.log" 2>&1 || true
  compose down -v --remove-orphans > /dev/null 2>&1 || true
  rm -f .env backup.env mailpit.env "$key" "$override"
}
trap cleanup EXIT

# The real email lines out, the demo block's in.
sed -e "s|^OPEN_AMS_IMAGE=.*|OPEN_AMS_IMAGE=$image|" -e "s|^OPEN_AMS_BACKUP_IMAGE=.*|OPEN_AMS_BACKUP_IMAGE=$backup_image|" \
    -e 's/ams\.example\.org/localhost/g' \
    -e "s/^POSTGRES_PASSWORD=.*/POSTGRES_PASSWORD=$(openssl rand -hex 16)/" \
    -e "s/^SECRET_KEY=.*/SECRET_KEY=$(openssl rand -hex 32)/" \
    -e 's/^COMPOSE_PROFILES=[^ ]*/COMPOSE_PROFILES=db,backup,demo/' \
    -e '/^OPEN_AMS_FROM_EMAIL=/d' -e '/^EMAIL_/d' \
    -e 's/^# \(OPEN_AMS_FROM_EMAIL=noreply@demo\.invalid\)$/\1/' -e 's/^# \(EMAIL_[A-Z_]*=\)/\1/' \
    env.example > .env
cat >> .env << 'END'
OPEN_AMS_METRICS_TOKEN=smoke
OPEN_AMS_ASSOCIATION_NAME=Smoke Test Association
OPEN_AMS_ASSOCIATION_EMAIL=info@example.org
OPEN_AMS_ADMIN_EMAIL=admin@example.org
OPEN_AMS_ADMIN_GIVEN_NAME=Ada
OPEN_AMS_ADMIN_FAMILY_NAME=Quill
END
cat > mailpit.env << 'END'
MP_SMTP_RELAY_MATCHING='^owner@example\.com$'
MP_SMTP_RELAY_HOST=upstream
MP_SMTP_RELAY_PORT=1025
MP_SMTP_RELAY_OVERRIDE_FROM=owner@example.com
END
cat > "$override" << END
services:
  upstream:
    image: $(sed -n 's|^ *image: \(axllent/mailpit:.*\)|\1|p' compose.yaml)
    ports: ["127.0.0.1:8026:8025"]
END
touch backup.env
docker run --rm --entrypoint age-keygen "$backup_image" > "$key" 2> /dev/null
sed -e 's|^OPEN_AMS_BACKUP_REMOTE=.*|OPEN_AMS_BACKUP_REMOTE=/work/offsite|' -e '/^RCLONE_CONFIG_OFFSITE_/d' \
    -e "s|^OPEN_AMS_BACKUP_AGE_RECIPIENTS=.*|OPEN_AMS_BACKUP_AGE_RECIPIENTS=$(sed -n 's/^# public key: //p' "$key")|" \
    backup.env.example > backup.env

compose up -d --wait --quiet-pull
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
check "a PDF is made (WeasyPrint's libraries, D-0169)" "$(compose exec -T web python -c \
  'import weasyprint; print(weasyprint.HTML(string="<p>x</p>").write_pdf()[:5].decode())' 2> /dev/null)" "%PDF-"
check "worker is running" "$(compose ps --status running --services | grep -c '^worker$')" 1
# First-run setup from the environment (D-0206): association and first staff account made, no setup link left open.
check "setup finished from the environment" "$(compose exec -T web django-admin shell --no-imports -c \
  'from open_ams.setup.service import is_finished; from open_ams.people.federation import this_association
print(is_finished(), this_association().name)' 2> /dev/null)" "True Smoke Test Association"
check "no setup link printed" "$(compose logs --no-color migrate | grep -c 'setup/?token=')" 0
check "setup screen closed" "$(curl -sk -o /dev/null -w '%{http_code}' https://localhost/setup/)" 404

# The demo profile's mail catcher (#104): every message lands in its inbox; only the matching address is relayed.
count() {  # count PORT QUERY: messages the Mailpit on 127.0.0.1:PORT holds for a search
  curl -s "http://127.0.0.1:$1/api/v1/search?query=$2" | python3 -c 'import json, sys; print(json.load(sys.stdin)["messages_count"])'
}
arrived() {  # arrived PORT QUERY: count, after waiting up to 30 s for a first message
  local n=0
  for _ in $(seq 30); do n=$(count "$@"); [ "$n" != 0 ] && break; sleep 1; done
  echo "$n"
}
check "inbox on the loopback only" "$(compose port mailpit 8025)" "127.0.0.1:8025"
check "inbox not behind Caddy" "$(curl -sk https://localhost/api/v1/info | grep -c '"Version"')" 0
check "no warning about the sender" "$(compose exec -T web django-admin check --deploy 2>&1 | grep -c 'notifications.W001')" 0
compose exec -T web django-admin send_test_message test@example.org > /dev/null
compose exec -T web django-admin send_test_message owner@example.com > /dev/null
check "test message caught" "$(arrived 8025 to:test@example.org)" 1
check "message to the relayed address caught too" "$(arrived 8025 to:owner@example.com)" 1
check "relayed, from the override address" "$(arrived 8026 'to:owner@example.com%20from:owner@example.com')" 1
check "other addresses not relayed" "$(count 8026 to:test@example.org)" 0

# Backups (D-0097, D-0146): one backup, a test restore, then a live restore after the media files changed.
compose exec -T web sh -c 'mkdir -p /data/media/documents && echo one > /data/media/documents/a.txt'
check "backup now" "$(compose exec -T backup open-ams-backup now 2>&1 | grep -c 'finished')" 1
check "daily and monthly copies" "$(compose exec -T backup open-ams-backup list | grep -c 'open-ams-.*\.tar\.age')" 2
check "metrics show the backup" "$(curl -sk -H 'Authorization: Bearer smoke' https://localhost/metrics |
  grep -c '^open_ams_backup_last_success_timestamp_seconds{kind="backup"} [1-9]')" 1
check "metrics: no backup missed" "$(curl -sk -H 'Authorization: Bearer smoke' https://localhost/metrics |
  grep '^open_ams_backup_missed ')" "open_ams_backup_missed 0.0"
check "test restore" "$(compose run --rm -T restore --test latest < "$key" 2> /dev/null | tail -1)" "RESTORE TEST PASSED"
check "restore without a key is refused" "$(compose run --rm -T restore --test latest < /dev/null 2>&1 |
  grep -c 'not an age identity')" 1
compose exec -T web sh -c 'rm /data/media/documents/a.txt && echo two > /data/media/b.txt'
check "live restore refused while the app runs" "$(compose run --rm -T restore --live latest --yes < "$key" 2>&1 |
  grep -c 'stop the app first')" 1
compose stop web worker > /dev/null 2>&1
check "live restore" "$(compose run --rm -T restore --live latest --yes < "$key" 2> /dev/null |
  grep '^RESTORE')" "RESTORE PASSED"
compose up -d --wait > /dev/null 2>&1
check "after the live restore: /readyz" "$(curl -sk https://localhost/readyz)" '{"status": "ok"}'
check "after the live restore: media as backed up" "$(compose exec -T web sh -c \
  'cat /data/media/documents/a.txt; ls /data/media/b.txt 2>&1 | grep -c "No such"')" "one
1"
exit "$fail"
