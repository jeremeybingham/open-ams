# Release notes

Each release lists its changes, every migration (and any that are slow on large tables) and changed settings (D-0098).

## Unreleased (v0.1)

- Project scaffold: `open_ams` and `open_ams_realtor` packages on Python 3.14 and Django 6.0, settings from the
  environment (`DATABASE_URL`, `SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS`, `OPEN_AMS_LAYERS`, `LANGUAGE_CODE`,
  `STATIC_ROOT`), local PostgreSQL 18, and the `tools/check.sh` gate (#11). Migrations: none of our own.
- CI on GitHub Actions: `tools/check.sh` on PostgreSQL 18, a DCO sign-off check on pull requests
  (`tools/dco-check.sh`), pip-audit on the locked packages, a gitleaks secret scan; weekly Dependabot updates for
  Python packages and Actions (#12). Migrations: none.
- Background jobs (#13, D-0019, D-0108, D-0128): `open_ams.jobs` on Procrastinate 3 (`@task`, `@schedule`, failed and
  stuck job lists), the `manage.py worker` process, and a nightly pruning job that keeps finished jobs 30 days and
  failed jobs a year. New settings: `OPEN_AMS_TIME_ZONE`, `OPEN_AMS_RETENTION_FINISHED_JOBS_DAYS`,
  `OPEN_AMS_RETENTION_FAILED_JOBS_DAYS`. Migrations: Procrastinate's own (its tables, types and functions; new and
  empty, so fast).
