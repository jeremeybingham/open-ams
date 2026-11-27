# Release notes

Each release lists its changes, every migration (and any that are slow on large tables) and changed settings (D-0098).

## Unreleased (v0.1)

- Project scaffold: `open_ams` and `open_ams_realtor` packages on Python 3.14 and Django 6.0, settings from the
  environment (`DATABASE_URL`, `SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS`, `OPEN_AMS_LAYERS`, `LANGUAGE_CODE`,
  `STATIC_ROOT`), local PostgreSQL 18, and the `tools/check.sh` gate (#11). Migrations: none of our own.
- CI on GitHub Actions: `tools/check.sh` on PostgreSQL 18, a DCO sign-off check on pull requests
  (`tools/dco-check.sh`), pip-audit on the locked packages, a gitleaks secret scan; weekly Dependabot updates for
  Python packages and Actions (#12). Migrations: none.
