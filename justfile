# SPDX-License-Identifier: AGPL-3.0-or-later
# Everyday development commands (#112). `just` lists them; each is a short command that also works by hand.
# Settings come from the environment as usual; the defaults below match compose.dev.yaml.

set shell := ["bash", "-euo", "pipefail", "-c"]

db_port := env("OPEN_AMS_DB_PORT", "5432")
dev_db_url := "postgres://open_ams:open_ams@localhost:" + db_port + "/"

db_url := env("DATABASE_URL", dev_db_url + "open_ams")
# The dev recipes run manage.py with DEBUG and the website on and mail to Mailpit; `check` and `test` use the same settings as CI.
dev_env := "DATABASE_URL=" + db_url + " DEBUG=" + env("DEBUG", "1") + " OPEN_AMS_WEBSITE=" + env("OPEN_AMS_WEBSITE", "1") + " OPEN_AMS_LAYERS=" + env("OPEN_AMS_LAYERS", "open_ams_realtor") + " EMAIL_BACKEND=" + env("EMAIL_BACKEND", "smtp") + " EMAIL_HOST=" + env("EMAIL_HOST", "localhost") + " EMAIL_PORT=" + env("EMAIL_PORT", env("OPEN_AMS_SMTP_PORT", "1025"))
manage := dev_env + " uv run python manage.py"

compose := "docker compose -f compose.dev.yaml"
psql := compose + " exec -T db psql -U open_ams -d postgres -v ON_ERROR_STOP=1 -c"

# list the recipes
default:
    @just --list

# start PostgreSQL and Mailpit (inbox on http://localhost:8025)
up:
    {{compose}} up -d --wait

# stop them (the database volume stays)
down:
    {{compose}} down

# migrate, then run the web server and the worker together; Ctrl-C stops both
dev: up
    {{manage}} migrate
    trap 'kill 0' EXIT; {{manage}} worker & {{manage}} runserver

# drop and recreate the dev database, then migrate (deletes everything in it)
reset: up
    {{psql}} "DROP DATABASE IF EXISTS open_ams WITH (FORCE)"
    {{psql}} "CREATE DATABASE open_ams"
    {{manage}} migrate

# Logins demo-staff@example.org and demo-member@example.org get their codes in Mailpit.
# a fresh dev database filled with the invented demo association (deletes everything in it)
demo members="200": reset
    {{manage}} demo_data --members {{members}}

# a scratch database for a big demo run, kept apart from the dev one: just scratch-db open_ams_demo 10000
scratch-db name members="10000": up
    {{psql}} "CREATE DATABASE {{name}}"
    {{dev_env}} DATABASE_URL={{dev_db_url}}{{name}} uv run python manage.py migrate
    {{dev_env}} DATABASE_URL={{dev_db_url}}{{name}} uv run python manage.py demo_data --members {{members}}
    @echo "use it with DATABASE_URL={{dev_db_url}}{{name}}; drop it with: just drop-db {{name}}"

# drop a scratch database
drop-db name:
    @[ "{{name}}" != open_ams ] || { echo "drop-db is for scratch databases; use just reset for the dev one"; exit 1; }
    {{psql}} "DROP DATABASE IF EXISTS {{name}} WITH (FORCE)"

# the whole local gate (tools/check.sh)
check: up
    DATABASE_URL={{db_url}} tools/check.sh

# pytest with arguments, for example: just test tests/reports -x
test *args: up
    DATABASE_URL={{db_url}} SECRET_KEY=test-only OPEN_AMS_LAYERS=open_ams_realtor uv run pytest {{args}}

# send a test message through the configured email (arrives in Mailpit)
mail to="you@example.org":
    {{manage}} send_test_message {{to}} --now

# print webhook pushes on http://localhost:8090/ (tools/webhook-catcher.py --help for --secret and --status)
hooks *args:
    uv run python tools/webhook-catcher.py {{args}}
