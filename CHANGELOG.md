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
- Change history (#14, D-0021, D-0100, D-0108, D-0130): `open_ams.history` on django-pghistory 3 (`@track`,
  `context`, `events_for`), with the user and path of each request on its changes; staff accounts and their group and
  permission links tracked (no password hashes); Wagtail 7.4 installed for its audit log of admin actions
  (`log_action`); login, logout and failed-login records and access records (`record_access`), pruned after a year.
  New setting: `OPEN_AMS_RETENTION_ACCESS_RECORDS_DAYS`. Migrations: `history.0001_initial` (new tables and
  triggers on `auth_user` and its link tables), plus Wagtail's, taggit's and pghistory's own; all on new or small
  tables, so fast.
- Reporting catalogue base (#15, D-0070, D-0101, D-0131): `open_ams.reporting` with sources, fields (stable keys,
  former keys, types, computed fields, permission, sensitive and personal flags) and relations, declared in each app's
  `catalogue.py`; `resolve()` for field paths across relations; a system check (`reporting.E001`) and a generated
  test per field. No sources yet (they come with the modules). Migrations: none.
- Permission service (#16, D-0025, D-0101, D-0106, D-0132): `open_ams.permissions` with action permissions on
  Django groups as roles, five starter roles (executive, membership, accounting, education, read-only) installed by
  `migrate`, the field policy on catalogue fields (see, edit, sync-only per actor; sensitive fields off until switched
  on, then behind `permissions.view_sensitive`) and record scopes as query filters, declared in each app's
  `access.py`; a system check (`permissions.E001`). Groups and their permissions now appear in the change history.
  `django.contrib.postgres` is installed. Migrations: `permissions.0001_initial` (new tables, triggers on the new
  role table) and `history.0002_tracked_groups` (triggers on `auth_group` and its permission links); small tables,
  so fast.
