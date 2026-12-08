# AGENTS.md

Guidance for AI coding agents and people working in this repository (tool-neutral).

open-ams is an open-source association management system (AMS): a Django and PostgreSQL application with a staff
back office, a member portal and a Wagtail website. It has core modules (people, groups, memberships, requirements
tracking, events and a thin accounting layer that hands off to QuickBooks or similar), plus optional **layers** that
add what one industry needs; the first is for REALTOR® associations (NAR M1/NRDS data, Code of Ethics, licenses). It
runs on one server or on Kubernetes. It is not an accounting package, an email marketing tool or an LMS: it connects
to those. Its principles (staff first, use what works, customize as needed, reduce complexity, repeat what works,
above all interoperability) are in `docs/plan/03-product.md` and settle open choices (D-0183).

**Stage: v0.3 done** (latest release 0.2.0, 2026-11-30). Now v0.3.1 staff admin polish (#162), then v0.3.2 staff
essentials (#188, D-0198). Then v0.4 money once the accountant's review of `docs/plan/07-money.md` is in; if late, the
REALTOR® layer's work that needs no money goes first. Milestones and the definition of done: `docs/plan/12-roadmap.md`.
What each module holds: `docs/dev/layout.md`.

## Finding things

| You want | Go to |
|---|---|
| All documentation by topic (plans, guide, theming, install) | `docs/README.md` |
| Decisions made so far, with reasons | `docs/decisions.md` |
| Roadmap, milestones, definition of done | `docs/plan/12-roadmap.md` |
| Adding a module or a layer: every registry and extension point | `docs/dev/adding-a-module.md` |
| Repository layout, module by module | `docs/dev/layout.md` |
| All commands, settings, CI, releases | `docs/dev/commands.md` |
| Test setup, browser tests, known traps | `docs/dev/testing.md` |
| Settings and the environment variables they read | `src/open_ams/settings.py` (docstring) |
| Installing on one server (Docker Compose) | `deploy/compose/README.md` |
| Release notes; security; accessibility | `CHANGELOG.md`; `SECURITY.md`; `ACCESSIBILITY.md` |
| Source material (M1 reference, market research) | Not in this repo (D-0127, D-0181); summary in `docs/plan/01-research-summary.md` |
| Current state and next step (local, git-ignored) | `SESSION.md` |

## Build and test

Python 3.14 and Django 6.1 through `uv` (D-0015); dependencies pinned in `uv.lock`. More in `docs/dev/commands.md`.

```sh
uv sync                                         # create .venv with the app and dev tools
docker compose -f compose.dev.yaml up -d --wait # local PostgreSQL 18 on 5432 and Mailpit (inbox localhost:8025)
tools/check.sh                                  # the whole local gate; run before finishing any change
uv run pytest tests/test_scaffold.py -q         # one test file (needs DATABASE_URL and SECRET_KEY)
uv run pytest -m "not browser"                  # leave out the browser tests (axe, CSP)
tools/dco-check.sh origin/main                  # the DCO check on your branch before pushing
uv run python manage.py worker                  # background jobs and schedules (--one-shot: due jobs, then stop)
docker build -t open-ams:dev .                  # the container image; tools/compose-smoke.sh checks the install
```

Everyday recipes are in the `justfile` (`just` lists them: `dev`, `reset`, `demo`, `check`, `test`, `mail`, `hooks`).
Settings come only from the environment: `DATABASE_URL` (PostgreSQL only) and `SECRET_KEY` unless `DEBUG=1`;
`OPEN_AMS_LAYERS=open_ams_realtor` turns the layer on; `OPEN_AMS_WEBSITE=1` serves the website at `/`; the rest are in
the settings docstring. `tools/check.sh` sets defaults matching `compose.dev.yaml` and turns every layer on. CI runs
`check.sh`, the DCO check, `pip-audit` and gitleaks on every PR (all four required to merge, D-0129). There are no
automated update PRs (D-0197): bump Python packages and Actions by hand.

## Rules that must hold

- A decision is recorded in `docs/decisions.md` (number, date, who decided, reason) in the same change that relies on
  it. A decision is changed by a new entry that supersedes the old one, never by editing the old one.
- Planning documents are plain markdown in `docs/`.
- Source material (the M1 schema files, `crm_research.pdf`) stays out of this repository (D-0127); notes about it go in `docs/`.
- Write the mark as REALTOR® (capitals and ®) in prose: docs, README, help and message text. Code (identifiers,
  package names such as `open_ams_realtor`) and interface labels may leave the ® out (D-0182).
- No real member data in the repo, issues or PRs; examples are invented.
- Every bug fixed gets a regression test (once there is code).
- Docs change in the same commit as the behavior they describe (`docs/README.md` lists what to check).
- The code is AGPL-3.0 (`LICENSE`). Every commit is signed off under the Developer Certificate of Origin
  (`git commit -s`); there is no contributor agreement (D-0011).
- One install serves one association: no tenant column or schema switching in the code (D-0012).
- A change to a record goes through the service that owns it, never through logic held only in a screen, so the API
  can make the same change under the same rules; every important record is meant to be editable through the API and
  the screens are optional (D-0196).
- Every user-facing string is marked for translation; nothing hard-codes the US where a setting would do (D-0014).
- The core package `open_ams` never imports a layer package such as `open_ams_realtor` (D-0016).
- Background jobs go through `open_ams.jobs`, never Procrastinate directly (D-0019); import-linter checks it.
- Change history goes through `open_ams.history`, never pghistory directly (D-0130); import-linter checks it. Nothing
  personal goes into a history context or an access record's target (D-0099).
- Backups and restores go through `deploy/compose/backup/open-ams-backup`; it writes `backups_backuprun` with plain
  SQL, so a change to `open_ams.backups.models.BackupRun` changes the script too (`tests/backups` checks the columns).
- PostgreSQL is the only required service; anything else (Redis, a search server) stays optional (D-0020).
- Money is `Decimal`, never float; times are stored in UTC (D-0021).
- Core modules depend only downward (people at the bottom); import-linter checks it once there is code (D-0024).
- A layer extends the core only through its extension points; it never edits core tables (D-0025).
- The core sets no ranking among memberships (no primary/secondary); such rules live in layers (D-0035).
- Every membership status change goes through the one lifecycle service (`open_ams.memberships.lifecycle.move`);
  nothing changes an existing membership's status directly; no suspension or termination happens without a staff member's own
  move or staff confirming the batch (D-0036, D-0041, D-0158).
- Every money change goes through the one ledger service; an issued invoice or payment is never edited, only
  voided, credited, refunded or written off; card data never touches our servers (D-0044, D-0052, provisional).
- Sales tax is calculated by the core and frozen on the invoice when it is issued (D-0055).
- Every message goes through `open_ams.notifications`: stored as a message record, sent by the configured delivery
  backend, and checked against the person's subscription topics; no module sends email directly (D-0062, D-0066).
- Reports, saved lists, dashboards and queues read through the `open_ams.reporting` catalogue; report definitions are
  versioned JSON compiled to the ORM, never SQL from users; catalogue field keys are a public interface; a published
  report runs with its publisher's permissions (D-0070, D-0072, D-0081).
- The REALTOR® layer reaches M1 only through its `M1Adapter`; every exchange is logged; NAR's M1 Developers Guide
  text is not copied into this repository (D-0082, D-0085).
- Every permission check goes through the one permission service: action permissions bundled in roles, the field
  policy on catalogue fields (including M1 access codes and sensitive fields) and record scopes applied as query
  filters; no view, export or API endpoint checks fields or records its own way (D-0106, D-0101).
- An upgrade never needs a manual SQL step, and a release never renames or drops a column it stopped using in the
  same release (D-0098).
- No personal data in log lines, metrics or error reports (D-0099).
- No inline scripts or styles outside the Wagtail admin: the Content Security Policy blocks them (D-0143). Put code in
  static files; a page that needs a different policy sets it with `csp_override`. Pages call no other site, except
  the video players' frames on a website page holding a video (D-0186).
- Every source file starts with `SPDX-License-Identifier: AGPL-3.0-or-later` (D-0116); after a shebang line if it has one.
  The copyright line comes from `REUSE.toml`.
- A feature is finished only when it meets the definition of done in `docs/plan/12-roadmap.md` (D-0113).
- A new module or layer follows `docs/dev/adding-a-module.md` (registries, extension points, screens, portal, website).

## Where things are

```
src/open_ams/        the core package, one Django app per module (each module's detail: docs/dev/layout.md)
  platform:          jobs, history, accounts, reporting, permissions, observability, core, imports, demo,
                     attention, backups, notifications, branding, setup
  domain:            people, groups, staffwork, memberships, requirements, documents, billing (mock until v0.4)
  reporting:         lists, reports, api
  member-facing:     portal, website, directory
src/open_ams_realtor/ the REALTOR® layer (app label `realtor`)
tests/               pytest, mirrors src/
docs/                plans (docs/plan/), decisions, guide, developer notes (docs/dev/); index docs/README.md
deploy/compose/      the one-server install and the backup image
tools/               check.sh (local gate), dco-check.sh, compose-smoke.sh, load-test.sh, webhook-catcher.py
loadtest/            the Locust file and load-test logins
manage.py, justfile, pyproject.toml, uv.lock, Dockerfile, compose.dev.yaml, REUSE.toml, LICENSES/, .github/
```
