# Commands, settings, CI and releases

The full reference behind the short "Build and test" section of `AGENTS.md`.

## Commands

Python 3.14 and Django 6.1 through `uv` (D-0015); dependencies pinned in `uv.lock`.

```sh
uv sync                                         # create .venv with the app and dev tools
docker compose -f compose.dev.yaml up -d --wait # local PostgreSQL 18 on 5432 and Mailpit (SMTP 1025, inbox
                                                # http://localhost:8025); OPEN_AMS_DB_PORT, OPEN_AMS_MAILPIT_PORT and
                                                # OPEN_AMS_SMTP_PORT move them; all on 127.0.0.1 only
tools/check.sh                                  # the whole local gate; run before finishing any change
uv run pytest tests/test_scaffold.py -q         # one test file (needs the variables below)
docker build -t open-ams:dev .                  # the container image (D-0023, D-0145)
docker build -t open-ams-backup:local deploy/compose/backup   # the backup service's image (D-0146)
tools/compose-smoke.sh open-ams:dev open-ams-backup:local     # deploy/compose on https://localhost, checked
                                                # (backup and restore, demo mail catcher too), then removed
tools/load-test.sh open-ams:dev                 # load test and footprint on a 2-CPU, 4 GB box (D-0149, D-0195):
                                                # about 25 min, ~2 GB of Docker volume; results in /tmp/open-ams-load/
```

## Settings

Settings come only from the environment: `DATABASE_URL` (PostgreSQL only) and `SECRET_KEY` unless `DEBUG=1`;
`OPEN_AMS_LAYERS=open_ams_realtor` turns the layer on; `OPEN_AMS_WEBSITE=1` serves the public website at `/` (D-0185); `OPEN_AMS_S3_BUCKET` keeps uploaded files in a private bucket (D-0192); `OPEN_AMS_TEMPLATES_DIR` holds an association's own templates, searched first (D-0187); this install's association is set up at first run (D-0206: the setup link `migrate` prints, `setup_link` for a new one, or `OPEN_AMS_ASSOCIATION_*` and `OPEN_AMS_ADMIN_*` in the environment, which win) and stored in the database; `OPEN_AMS_ASSOCIATION`
still overrides it by UUID; `OPEN_AMS_OPERATING_YEAR_START` (`MM-DD`) sets the operating (fiscal) year, read
through `open_ams.years` (D-0177); the rest are listed in the settings docstring.
`tools/check.sh` sets defaults matching `compose.dev.yaml` and turns every layer on. Its steps: doc links, `reuse lint`, `ruff check`, `ruff format --check`, `lint-imports`
(contracts in `pyproject.toml`), a database connection, `makemigrations --check`, `pytest`.

## CI and release images

CI (`.github/workflows/ci.yml`, D-0103, D-0126) runs on every pull request and on `main`: `check.sh` against a
PostgreSQL 18 service, the DCO check (`tools/dco-check.sh BASE`, every non-merge commit needs `Signed-off-by`;
Dependabot's PRs are exempt), `pip-audit` on the packages in `uv.lock`, and a gitleaks secret scan of the whole
history (reviewed false positives go in `.gitleaksignore` by fingerprint). Those four checks are required to merge
into `main` (D-0129). A fifth job builds both images and runs `tools/compose-smoke.sh` (D-0145; not required yet).
Release images (`.github/workflows/release.yml`, D-0147): a `v*` tag, or a run by hand (`test-<commit>` images), builds the app
and backup images, scans them with Trivy (fixable HIGH/CRITICAL fails), publishes them to GHCR with an SPDX SBOM and
signs them with cosign; keyless once the repository is public, a per-run key and no public log while private, and
release tags are refused while private (D-0181). A finding in the base image is fixed in the Dockerfile, not ignored. There are no automated update PRs (D-0197): bump Python packages and Actions by hand.

## The justfile and other commands

Everyday commands are in the `justfile` (`just` lists them; `just` is optional, each recipe is a short command that
works by hand): `up`/`down` (dev services), `dev` (migrate, then runserver and the worker together), `reset` (an empty
dev database), `demo [MEMBERS]` (reset, then `demo_data`; the demo logins' codes arrive in Mailpit), `scratch-db NAME
[MEMBERS]` / `drop-db NAME` (a separate database for big demo runs), `check`, `test ARGS`, `mail [TO]`
(`send_test_message`) and `hooks` (`tools/webhook-catcher.py`). The dev recipes run `manage.py` with `DEBUG=1`,
`OPEN_AMS_WEBSITE=1` (the demo site at `/`) and `EMAIL_BACKEND=smtp` to the dev Mailpit; `check` and `test` use CI's settings. To watch published-report webhooks
(D-0173): `just hooks --secret SECRET` (the target's secret from the publication's staff screen; `--status 500` tests
the retries), add `http://localhost:8090/` as the publication's webhook target (`http://` only while DEBUG is on),
run it and let the worker deliver.

```sh
tools/dco-check.sh origin/main                  # the DCO check on your branch before pushing
uv run python manage.py worker                  # run background jobs and schedules (--one-shot: due jobs, then stop)
```

```sh
uv run python manage.py import_file people members.csv --user EMAIL --suggest   # test run of a file; --run imports
uv run python manage.py demo_data --members 1000 --files /tmp/demo           # invented association, empty database only
uv run python manage.py setup_link                                           # a new first-run setup link (D-0206)
uv run python manage.py send_test_message you@example.org --now              # check the email settings (EMAIL_BACKEND)
uv run python manage.py check_reports                                        # reports that no longer fit the catalogue
uv run python manage.py reporting_views enable --role "Read-only"            # views for outside tools (D-0176); refresh,
                                                                             # list, columns, disable
```

## Images, smoke test and releases by hand

- `tools/compose-smoke.sh` needs ports 80 and 443 free and refuses to run while `deploy/compose/.env` exists. Never
  start a trial install with the Compose project name `open-ams` next to the dev services without `-p`: it once took
  over the dev `db` container (the dev project is named `open-ams-dev` for that reason).
- Image scan, as the release does it: `docker run --rm -v /var/run/docker.sock:/var/run/docker.sock -v
  trivy-cache:/root/.cache aquasec/trivy:0.76.2 image --scanners vuln --ignore-unfixed --severity CRITICAL,HIGH IMAGE`.
- cosign 3 signs without the public log only with `--use-signing-config=false --tlog-upload=false`.
- gitleaks locally: `docker run ... gitleaks:v8.30.1 git /repo -v`; a reviewed false positive goes in
  `.gitleaksignore` by fingerprint.
- A release: bump the version in `pyproject.toml` and run `uv lock`, add the `CHANGELOG.md` heading, open a PR; after
  it merges, `git tag -a vX.Y.Z` on `main` and push the tag. `release.yml` publishes and signs; check it with the
  `cosign verify` line in `deploy/compose/README.md` using an empty `DOCKER_CONFIG` (that checks an anonymous pull too).
- GHCR: GitHub refuses to delete a package's last version (with a misleading "more than 5000 downloads" error), and a
  package's visibility can only be changed in the web UI.
