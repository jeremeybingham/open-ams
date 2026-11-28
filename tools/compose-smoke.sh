#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Runs deploy/compose with an image on https://localhost, checks it answers, makes a backup and restores it (a test
# restore, then a live one), then removes it and its volumes. Backups go to a folder in the backup service's volume.
# Usage: tools/compose-smoke.sh [IMAGE [BACKUP_IMAGE]]   (defaults open-ams:dev and open-ams-backup:local; build them
# with: docker build -t open-ams:dev .   and   docker build -t open-ams-backup:local deploy/compose/backup)
# Needs ports 80 and 443 free. Uses its own project name, so it never touches another open-ams install.
set -euo pipefail
cd "$(dirname "$0")/../deploy/compose"
image=${1:-open-ams:dev}
backup_image=${2:-open-ams-backup:local}
project=open-ams-smoke
for f in .env backup.env; do
  [ -e "$f" ] && { echo "deploy/compose/$f exists; move it away first (this script writes its own)"; exit 1; }
done
key=$(mktemp)

# shellcheck disable=SC2329  # called by the trap
cleanup() {
  docker compose -p "$project" logs --no-color > "${TMPDIR:-/tmp}/open-ams-smoke.log" 2>&1 || true
  docker compose -p "$project" down -v --remove-orphans > /dev/null 2>&1 || true
  rm -f .env backup.env "$key"
}
trap cleanup EXIT

sed -e "s|^OPEN_AMS_IMAGE=.*|OPEN_AMS_IMAGE=$image|" -e "s|^OPEN_AMS_BACKUP_IMAGE=.*|OPEN_AMS_BACKUP_IMAGE=$backup_image|" \
    -e 's/ams\.example\.org/localhost/g' \
    -e "s/^POSTGRES_PASSWORD=.*/POSTGRES_PASSWORD=$(openssl rand -hex 16)/" \
    -e "s/^SECRET_KEY=.*/SECRET_KEY=$(openssl rand -hex 32)/" -e 's/^EMAIL_BACKEND=.*/EMAIL_BACKEND=console/' \
    env.example > .env
echo "OPEN_AMS_METRICS_TOKEN=smoke" >> .env
touch backup.env
docker run --rm --entrypoint age-keygen "$backup_image" > "$key" 2> /dev/null
sed -e 's|^OPEN_AMS_BACKUP_REMOTE=.*|OPEN_AMS_BACKUP_REMOTE=/work/offsite|' -e '/^RCLONE_CONFIG_OFFSITE_/d' \
    -e "s|^OPEN_AMS_BACKUP_AGE_RECIPIENTS=.*|OPEN_AMS_BACKUP_AGE_RECIPIENTS=$(sed -n 's/^# public key: //p' "$key")|" \
    backup.env.example > backup.env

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
check "a PDF is made (WeasyPrint's libraries, D-0169)" "$(docker compose -p "$project" exec -T web python -c \
  'import weasyprint; print(weasyprint.HTML(string="<p>x</p>").write_pdf()[:5].decode())' 2> /dev/null)" "%PDF-"
check "worker is running" "$(docker compose -p "$project" ps --status running --services | grep -c '^worker$')" 1

# Backups (D-0097, D-0146): one backup, a test restore, then a live restore after the media files changed.
compose() { docker compose -p "$project" "$@"; }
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
