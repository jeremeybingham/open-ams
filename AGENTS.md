# AGENTS.md

Guidance for AI coding agents and people working in this repository (tool-neutral).

open-ams is an open-source association management system (AMS): a Django and PostgreSQL application with a staff
back office, a member portal and a Wagtail website. It has core modules (people, groups, memberships, requirements
tracking, events and a thin accounting layer that hands off to QuickBooks or similar), plus optional **layers** that
add what one industry needs. The first layer is for REALTOR® associations (NAR M1/NRDS data, Code of Ethics, licenses).
It runs on one server for a small association, or on Kubernetes when it needs to be bigger. It is not an accounting
package, an email marketing tool or an LMS: it connects to those. It aims to be a free (open-source, no license fee) alternative to the systems
associations are locked into; its principles (staff first, use what works, customize as needed, reduce complexity,
repeat what works, above all interoperability) are in `docs/plan/03-product.md` and settle open choices (D-0183).

**Stage: v0.3 done** (v0.1 done 2026-11-27, v0.2 done 2026-11-28, v0.3 website and directory done 2026-11-30; first release v0.1.0, 2026-11-28; latest 0.2.0, 2026-11-30). Now v0.3.1, staff admin polish (tracker #162), then v0.3.2 staff essentials (tracker #188, D-0198: staff can add and edit people, organizations and memberships, and more). Then v0.4 money once the accountant's review of `docs/plan/07-money.md` is in; if it is late, the REALTOR® layer's work that needs no money goes first (`docs/plan/12-roadmap.md`). The project scaffold is in place (packages, settings, the local gate), the background-job
wrapper `open_ams.jobs`, the change history `open_ams.history`, the reporting catalogue base `open_ams.reporting`,
the permission service `open_ams.permissions`, monitoring in `open_ams.observability` (JSON logs, `/healthz`,
`/readyz`, `/metrics`, optional Sentry; D-0144), the platform app `open_ams.core` (code lists, custom fields,
sensitive-field switches), the import framework `open_ams.imports` (with its staff screens at `/admin/imports/`; D-0202), the demo data generator `open_ams.demo` and the domain modules `open_ams.people` (with
federation, duplicates, merge and the people importer; its staff screens at `/admin/people/duplicates/` and `merge/A/B/`, D-0203), `open_ams.groups` and `open_ams.memberships` (types,
memberships with any association, terms, eligibility checks; D-0153 to D-0156; the lifecycle service,
scheduled moves, the grace job and staff-confirmed batches; D-0157 to D-0162; online applications with checklist
steps; D-0164), credentials in `open_ams.requirements` (records, the "holds a credential type" check,
adapters for outside checks; D-0165; evidence with member submissions and staff approval; D-0166; the requirement engine with rules, exemptions and
stored statuses; D-0167; reminders and sanction batches; D-0168), letters and certificates in `open_ams.documents`
(document kinds and good-standing checks, PDFs with check codes, portal, batches and the public check page at
`/check/`; D-0169), saved lists in `open_ams.lists` (the filter language in `open_ams.reporting.filters`, dynamic
and static lists, sharing, exports, tags and bulk actions; D-0170), the report builder in `open_ams.reports` (list and summary
reports, editor with live preview, drill-down, background runs, exports; D-0171; JSON output, published reports
at `/api/v1/reports/` and their webhooks; D-0173; read-only standard reports; D-0174; the staff dashboard on the
admin home page; D-0175; reporting views for outside tools; D-0176), the REST API `open_ams.api` at
`/api/v1/` on Django Ninja (API client tokens, people, organizations and memberships read, and people,
organizations, their contact points, memberships and terms, and groups and their terms written, through the client's field policy and record
scopes, rate limit, call log; D-0172, D-0199, D-0200), the message records and direct email
backend `open_ams.notifications` (D-0139), the "Needs attention" work queue `open_ams.attention` (D-0163), logins in `open_ams.accounts` (django-allauth: password, emailed code,
passkeys, staff MFA; D-0141), the member portal shell `open_ams.portal` at `/portal/` (home and profile
through the field policy, saved by the people edit service; D-0142; the theme setting for the portal and the website, served at `/theme/`; D-0187), the public website `open_ams.website` (always installed, off until
`OPEN_AMS_WEBSITE` is set; the home page and site from a migration, Wagtail pages at `/`; D-0185; members-only pages and the website editor role; D-0189; form pages with spam checks; D-0190), the member directory `open_ams.directory` (off until staff turn it on; portal page, website page, embeddable snippet at `/directory/embed/`, API endpoint, opt-outs; D-0193), and the staff shell in the Wagtail
admin at `/admin/` (member list and member page; a mocked bill run in `open_ams.billing`, D-0138), and the container
image with the one-server Compose install in `deploy/compose/` (D-0145). The plan is in `docs/plan/`; the build order, milestones and definition of done are in
`docs/plan/12-roadmap.md`.

## Finding things

| You want | Go to |
|---|---|
| What the project is | `README.md` |
| All documentation by topic | `docs/README.md` |
| The planning process and the session list | `docs/plan/00-plan-for-the-plan.md` |
| Product definition: mission and principles, the API as the interface (D-0196), what it costs to run, users, size, scope, license, tenancy | `docs/plan/03-product.md` |
| Architecture and stack: why Python, Django and Wagtail, versions, layout, staff shell, jobs | `docs/plan/04-architecture.md` |
| Modules, layers and the people/groups data model | `docs/plan/05-modules-and-data-model.md` |
| Memberships, lifecycle and the requirement engine | `docs/plan/06-memberships-and-requirements.md` |
| Money: ledger, billing, payments, accounting hand-off (provisional) | `docs/plan/07-money.md` |
| Money questions for the accountant, item by item (A1 to M) | `docs/plan/07-money-accountant-review.md` |
| Events, education, email sending and preferences | `docs/plan/08-events-and-communications.md` |
| Staff UI, portal, website, saved lists and the report builder | `docs/plan/09-experience-and-reporting.md` |
| REALTOR® layer: M1 adapters, sync, COE, offices, eCommerce, RPAC | `docs/plan/10-realtor-layer.md` |
| Theming: the theme setting, contrast checks, template overrides, templates safe to override | `docs/theming.md` |
| Deployment, backups, upgrades, security, personal data, permissions, API clients, retention | `docs/plan/11-operations.md` |
| Roadmap: milestones, v0.1, v0.2, v0.3 and v0.3.2 issues, definition of done | `docs/plan/12-roadmap.md` |
| Decisions made so far, with reasons | `docs/decisions.md` |
| NAR M1 data reference and market research (source material) | Not in this repo and not public (D-0127, D-0181): kept in the owner's private docs repository; research summary in `docs/plan/01-research-summary.md` |
| How-to guide (users and staff): a demo system, first-run setup, people and organizations, memberships and applications | `docs/guide/README.md` |
| Installing on one server (Docker Compose), demo installs, upgrades, backups and restore | `deploy/compose/README.md` |
| Settings and the environment variables they read | `src/open_ams/settings.py` (docstring) |
| Release notes | `CHANGELOG.md` |
| How to report a vulnerability; supported versions | `SECURITY.md` |
| Accessibility statement: target, checks, known limitations, reporting a barrier | `ACCESSIBILITY.md` |
| Current state and next step (local, git-ignored) | `SESSION.md` |

## Build and test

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

Settings come only from the environment: `DATABASE_URL` (PostgreSQL only) and `SECRET_KEY` unless `DEBUG=1`;
`OPEN_AMS_LAYERS=open_ams_realtor` turns the layer on; `OPEN_AMS_WEBSITE=1` serves the public website at `/` (D-0185); `OPEN_AMS_S3_BUCKET` keeps uploaded files in a private bucket (D-0192); `OPEN_AMS_TEMPLATES_DIR` holds an association's own templates, searched first (D-0187); this install's association is set up at first run (D-0206: the setup link `migrate` prints, `setup_link` for a new one, or `OPEN_AMS_ASSOCIATION_*` and `OPEN_AMS_ADMIN_*` in the environment, which win) and stored in the database; `OPEN_AMS_ASSOCIATION`
still overrides it by UUID; `OPEN_AMS_OPERATING_YEAR_START` (`MM-DD`) sets the operating (fiscal) year, read
through `open_ams.years` (D-0177); the rest are listed in the settings docstring.
`tools/check.sh` sets defaults matching `compose.dev.yaml` and turns every layer on. Its steps: doc links, `reuse lint`, `ruff check`, `ruff format --check`, `lint-imports`
(contracts in `pyproject.toml`), a database connection, `makemigrations --check`, `pytest`.

CI (`.github/workflows/ci.yml`, D-0103, D-0126) runs on every pull request and on `main`: `check.sh` against a
PostgreSQL 18 service, the DCO check (`tools/dco-check.sh BASE`, every non-merge commit needs `Signed-off-by`;
Dependabot's PRs are exempt), `pip-audit` on the packages in `uv.lock`, and a gitleaks secret scan of the whole
history (reviewed false positives go in `.gitleaksignore` by fingerprint). Those four checks are required to merge
into `main` (D-0129). A fifth job builds both images and runs `tools/compose-smoke.sh` (D-0145; not required yet).
Release images (`.github/workflows/release.yml`, D-0147): a `v*` tag, or a run by hand (`test-<commit>` images), builds the app
and backup images, scans them with Trivy (fixable HIGH/CRITICAL fails), publishes them to GHCR with an SPDX SBOM and
signs them with cosign; keyless once the repository is public, a per-run key and no public log while private, and
release tags are refused while private (D-0181). A finding in the base image is fixed in the Dockerfile, not ignored. There are no automated update PRs (D-0197): bump Python packages and Actions by hand.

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

Adding a module: a Django app under `src/open_ams/<module>/`, listed in `INSTALLED_APPS`; if it is one of the
ordered core modules its place in the import-linter layers contract already exists (D-0024). Its background jobs go in
its `tasks.py` using `open_ams.jobs` (`@task`, `@schedule`); data it must prune registers with `register_pruner`.
Its models get change history with `@open_ams.history.track()` (then `makemigrations` adds the event model and triggers).
What it offers for reporting goes in its `catalogue.py` (`open_ams.reporting.register`, or `extend` from a layer); field
keys are public, so a rename keeps the old key in `former_keys`; mark non-personal fields `personal=False` and
D-0101's fields `sensitive=True`. A computed field that depends on today uses a database
function, not Python's date: the reporting views fix their SQL when built (D-0176). Its permissions go in its models' `Meta.permissions`; in its `access.py` it grants
them to the starter roles (`open_ams.permissions.grant`) and registers field rules (`FieldRule`, `sync_only`) and
record scopes (`Scope`); `manage.py check` (`permissions.E001`) catches unknown names. API clients see a field only
when its rule lists `Actor.API_CLIENT`, and may be limited only to scopes that list it; an API resource (what a
client's access names) is registered with `open_ams.api.resources.register_resource` (D-0172). A list staff may change is
a model on `open_ams.core.models.CodeList` with starter entries from a data migration; a record staff may extend
inherits `HasCustomFields`, and a sensitive field stays hidden until a `SensitiveField` row turns it on (D-0133).
The messages it sends are kinds registered in its `notifications.py` (`open_ams.notifications.register_kind`), with
default templates in `templates/notifications/<kind>/`; it sends with `open_ams.notifications.send(kind, to=...,
data=...)` (D-0062, D-0139).
Counts worth watching (queue depths, failures) go in its `metrics.py` with `open_ams.observability.register_gauge`,
imported from its `AppConfig.ready`; labels are kinds and statuses, never record IDs. Its log lines carry IDs and
counts, never names or addresses; extra values go in `extra={"fields": {...}}` (D-0099, D-0144).
What needs a person (items for the "Needs attention" queue) goes in its `attention.py`
(`open_ams.attention.register_source(QueueSource(kind, label, permission, items))`; items read through `scoped`, oldest
first, titles without names; D-0163).
What it can import goes in its `imports.py` (`open_ams.imports.register_importer`, `register_mapping`; D-0136). An importer reads the run being applied with `open_ams.imports.current_run()` to link what it creates (D-0166).
Its demo records go in its `demo.py` (`@open_ams.demo.register(key, fills=[...])`, D-0137); `tests/demo` fails when
one of its models gets no demo rows.
Its staff screens are Django views inside the Wagtail admin (D-0138): URLs and a menu item in its `wagtail_hooks.py`
(`register_admin_urls`, `register_admin_menu_item`), views on Wagtail's base views, every check through the permission
service. Where the item sits in the sidebar (a group, its short label and icon) is set in `open_ams/branding/menu.py`;
an item not named there stays at the top level. A panel or tab on the member page is registered from its `AppConfig.ready` with
`open_ams.people.staff.register_member_panel` (see `open_ams/groups/staff.py`); `register_organization_panel` does the same
for the organization page (see `open_ams/memberships/staff.py`).
A screen for a model is a Wagtail `ModelViewSet` with `permission_policy = ServicePermissionPolicy(Model)` from
`open_ams.permissions.wagtail` (see `open_ams/memberships/wagtail_hooks.py`).
Adding a page type for the website (D-0185): a Wagtail `Page` subclass in `open_ams/website/models.py` (or a layer's
own app) with `parent_page_types`/`subpage_types`, and a template that extends `website/base.html` and fills its
`content` block (the base sets the language, title, skip link, header and footer; no inline scripts or styles,
D-0143). Add its page to `tests/website/test_accessibility.py` (axe and CSP). Serving goes through
`open_ams.website.views.serve`, which checks `OPEN_AMS_WEBSITE` on every request; its URLs match every path, so new
app URLs go before it in `open_ams/urls.py`.
Page bodies are built from the blocks in `open_ams/website/blocks.py` (D-0186). A page type with block fields uses
`open_ams.website.page_forms` as its `base_form_class` (the heading-order check of `open_ams.website.headings`,
D-0194); a block whose template writes a heading adds its level to `headings.BLOCK_HEADINGS`; an image needs alt text
or the decorative mark. A block that shows records reads them
through the permission service as a website visitor (`visitor(request.user)`): it sees only fields whose rule lists
`Actor.VISITOR` and rows of scopes registered for that actor (`public_groups`, `public_group_terms`). Video players
come only from `WEBSITE_EMBED_FRAMES`, in our own frame (`open_ams/website/embeds.py`); a page holding one widens
its `frame-src` to those hosts. Menus are `website.Menu` snippets (main, footer), footer contact `FooterSettings`.
What a request may see of the page tree is `open_ams.website.visibility.visible_pages(request)` (search uses it; the
sitemap lists only pages with no restriction); a new kind of page restriction must hold there. Members-only pages
(D-0189) are `website.MembersOnly` rules, each on a Wagtail "logged-in users" restriction of its own; who is admitted
is `open_ams.website.members_only.admits` (the member's own scopes), checked on serving by a `before_serve_page`
hook and in search by `visibility.passes`. Page and collection rights of the starter roles (executive, website
editor) are installed by `open_ams.website.roles` after `migrate`, since `grant()` carries only plain permissions. Absolute
addresses for sharing and the sitemap come from `open_ams.website.seo.absolute` (`OPEN_AMS_BASE_URL`, else the
request), never Wagtail's `get_full_url` (the Site's host name is `localhost` on an untouched install). `/search/`,
`/sitemap.xml` and `/robots.txt` sit before the page pattern, so a page slugged `search` at the top is not reachable.
Form pages (D-0190) are `website.FormPage` on Wagtail's form builder; `open_ams.website.forms.serve` runs the spam
checks of `open_ams.website.spam` (honeypot, signed fill time, per-address rate limit in the cache) before storing a
`FormSubmission`; reading submissions needs `website.view_form_submissions` (a `filter_form_submissions_for_user`
hook) besides page rights; each form prunes its own submissions (`retention.py`).
Public pages are kept in the page cache (`open_ams.website.cache`, D-0192) for visitors without a session: a new
page type or block whose output depends on the visitor, the date or a query string must make its answer private
(set `request.website_private`), and a block showing records of another model adds that model's label to
`cache.WATCHED_LABELS` so a change empties the cache. Uploaded files go through Django's default storage (the volume,
or a private bucket with `OPEN_AMS_S3_BUCKET`): open them with `.open()`, never `.path`, and serve them from a view
that checks who may read them; only image renditions answer at `/media/images/` (`open_ams.website.media`).
The member directory (D-0193) reads as its own actor (`directory_reader()`): a field appears among those staff may
choose only when its rule lists `Actor.DIRECTORY`, and people come only from the `directory_*` scopes in
`open_ams/directory/access.py`. A layer adds a directory filter with
`open_ams.directory.registry.register_directory_search(DirectorySearch(key, label, apply, choices, public))` from its
`AppConfig.ready` (keys `q`, `type`, `page`, `limit`, `offset` are taken). A module adds a section to the portal's
profile page with `open_ams.portal.registry.register_profile_section` (see `open_ams/directory/portal.py`).
A layer adds membership eligibility checks, benefit flags, types, validators and application checks through
`open_ams.memberships.registry` (`register_check`, `register_benefit`, `register_type`, `register_validator`,
`register_application_check`: runs on submission and before approval, returns a reason or `None`, never rejects);
`migrate` creates its types once and never overwrites them (D-0153). A layer checks credentials with outside issuers (a licence
board) by registering an adapter with `open_ams.requirements.credentials.register_adapter(CredentialAdapter(key,
label, run, types))`; `run` returns a `CheckResult` and raises when the issuer cannot be reached (D-0165). A layer adds a requirement rule
type with `open_ams.requirements.rules.register_rule_type(RuleType(key, label, evaluate, needs))`; `evaluate(person,
rule, window)` returns an `Outcome` (D-0167). A module or layer adds a good-standing check with `open_ams.documents.registry.register_standing_check(StandingCheck(key,
label, check))` (returns a reason or `None`) and a letter or certificate with `register_kind(DocumentKind(...))` (D-0169).
A module or layer adds a relative date to the filter language with
`open_ams.reporting.filters.register_relative_date(RelativeDate(key, label, resolve, ...))` (`resolve(today, arg)`
returns the first and last day), a standard report with
`open_ams.reports.standard.register_standard(StandardReport(key, name, description, definition))` (written
read-only after every `migrate`, D-0174), a dashboard tile with
`open_ams.reports.dashboard.register_tile(Tile(key, label, report=STANDARD_KEY))` (or `template`, `context`,
`shown` for a tile of its own; D-0175) and a bulk action on saved lists with
`open_ams.lists.actions.register_action(BulkAction(key, label, sources, permissions, form, describe, run))`; nothing
runs before staff confirm the description and row count (D-0170).
A layer maps its status codes onto the core states with
`register_status_codes` and reacts to moves through `open_ams.memberships.signals.status_changed` (D-0161). A catalogue field holding a row's in-force
dates is marked `dated=True` (D-0152). A tracked model with a `ParentalKey` passes `event_fields` to
`history.track` so its event model gets a plain foreign key instead.
Colours on portal and website pages come from the custom properties (`--portal-*`, `--site-*`) the theme sets
(D-0187); a new pair of theme colours on a page joins `open_ams.portal.theme.PAIRS` so its contrast is checked. A
template listed in `docs/theming.md` as safe to override keeps its name, blocks and context, or the change goes in the
release notes.
Its member portal pages are views under its own URLs on the `portal/base.html` template, registered from its
`AppConfig.ready` with `open_ams.portal.register_page(PortalPage(...))` so they appear in the portal navigation; they
read and write only through the permission service with the `member(user)` subject (D-0142).

```sh
uv run python manage.py import_file people members.csv --user EMAIL --suggest   # test run of a file; --run imports
uv run python manage.py demo_data --members 1000 --files /tmp/demo           # invented association, empty database only
uv run python manage.py setup_link                                           # a new first-run setup link (D-0206)
uv run python manage.py send_test_message you@example.org --now              # check the email settings (EMAIL_BACKEND)
uv run python manage.py check_reports                                        # reports that no longer fit the catalogue
uv run python manage.py reporting_views enable --role "Read-only"            # views for outside tools (D-0176); refresh,
                                                                             # list, columns, disable
```

Browser tests (marker `browser`; the `browser` fixture is in `tests/conftest.py`) run axe on the portal and login pages
(`tests/portal/test_accessibility.py`, D-0077, D-0142) and fail on any Content Security Policy violation on portal,
login and staff pages (`tests/core/test_csp_browser.py`, D-0143) in Playwright's Chromium. Locally they skip when no Chromium is found; set `OPEN_AMS_CHROMIUM` to a
Chromium binary or run `uv run playwright install chromium`. In CI (`CI` set) a missing browser fails the test.
`uv run pytest -m "not browser"` leaves them out.
A change to what is checked, or a known accessibility limitation fixed or found, updates `ACCESSIBILITY.md`.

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

## Where things are

```
src/open_ams/            the core package: settings, urls, wsgi/asgi, gunicorn_conf; one Django app per module
src/open_ams/years.py    the operating (fiscal) year: the year holding a day, its name and span (D-0177)
src/open_ams/jobs/       the job wrapper: task/schedule decorators, worker command, failed/stuck lists, pruning
src/open_ams/history/    change history (pghistory), Wagtail audit log helper, login and access records
src/open_ams/accounts/   the user model and logins (`accounts.User`, allauth adapter, password breach check, staff
                         session and MFA middleware; portal invitations (invitations.py, D-0201) and their staff
                         actions and public link; D-0031, D-0140, D-0141)
src/open_ams/reporting/  the reporting catalogue: sources, fields, relations; system check and per-field test helper;
                         the filter language shared by saved lists and reports (filters.py)
src/open_ams/permissions/ the permission service: roles (groups), starter roles, field rules, record scopes, system
                         check; Wagtail permission policy (wagtail.py)
src/open_ams/observability/ monitoring: JSON log formatter, request IDs and access lines, /healthz, /readyz,
                         /metrics (register_gauge), Sentry set-up and scrubber (D-0099, D-0144)
src/open_ams/core/       platform: code-list base, custom fields (definitions, validation), sensitive-field switches,
                         the Content Security Policy middleware (D-0143), the private S3 storage (storage.py, D-0192)
src/open_ams/imports/    platform: import framework (files, mappings, test run, import job, report, import_file command);
                         staff screens: history, upload, mapping, test run, import, row by row (views.py, D-0202)
src/open_ams/demo/       platform: demo data generator (demo_data command, steps from each app's demo.py, word lists)
src/open_ams/attention/  platform: the "Needs attention" work queue (source registry, item states, staff screen,
                         gauge; the failed and stuck jobs sources; its counts are a dashboard tile; D-0069, D-0163)
src/open_ams/backups/    platform: backup run records, the morning missed-backup check, backup gauges (D-0146)
src/open_ams/people/     persons, organizations, relationships, email addresses, phones, addresses; federation;
                         duplicate rules and the merge service; the people importer and the person lookup other importers
                         share (imports.py); the edit service for people,
                         organizations, contact points and relationships (edit.py, D-0199) and the forms the staff
                         screens and the portal share (forms.py); staff list and member page (views.py, staff.py
                         panel registry, wagtail_hooks.py), add and edit screens (staff_edit.py), organization
                         list and page (organization_views.py)
src/open_ams/notifications/ message records and batches, message kinds, the direct backend and delivery job,
                         send_test_message command (D-0062, D-0139)
src/open_ams/branding/   the staff shell's look: colours (static/branding/staff-colours.css), mark, favicon and name
                         over Wagtail's admin templates; no models (#156); the sidebar's groups, labels and icons
                         (menu.py, #158)
src/open_ams/portal/     the member portal shell at /portal/: page registry, home and profile views, templates
                         (including the allauth layout override), portal.css (D-0075, D-0142); the theme setting
                         (models.py), contrast checks and stylesheet (theme.py), /theme/ views (D-0187)
src/open_ams/groups/     groups (committees, boards, chapters), positions and terms; the edit service (edit.py),
                         staff screens at /admin/association-groups/ (views.py, staff_edit.py, D-0204); member page panel
src/open_ams/staffwork/   staff notes and tasks (edit.py), the staff search providers (search.py), screens at /admin/work/
                         (views.py, D-0205); member page panels, My tasks tile, overdue-task queue source
src/open_ams/memberships/ membership types (registry of checks, benefits and layer types), memberships, terms and
                         their dates (terms.py), core eligibility checks; the lifecycle service (lifecycle.py),
                         batches (batches.py), the daily moves job; applications (applications.py) with their
                         portal pages (portal.py, urls_portal.py at /portal/memberships/); member and organization
                         page panel, type, status, batch and application screens (views.py, wagtail_hooks.py);
                         the edit service for memberships and terms added by hand (edit.py, D-0200) and its add
                         and edit screens (staff_edit.py); the membership importer (imports.py); online signup
                         (signup.py at /join/) and staff-started applications (D-0201)
src/open_ams/requirements/ credentials (D-0165): types, records, the "holds a credential type" eligibility check
                         (checks.py), the outside-check adapter registry (credentials.py), importer, member page
                         panel and add/edit screens (views.py, wagtail_hooks.py); evidence (D-0166: evidence.py,
                         importer, panel and screens, portal "My learning" at /portal/requirements/, attention.py);
                         requirement rules and the engine (D-0167: rule types in rules.py, cycles and stored
                         statuses in engine.py, recalculation in signals.py and tasks.py, exemption screens,
                         portal "My requirements"); reminders, sanction batches and reinstatement suggestions
                         (D-0168: consequences.py)
src/open_ams/documents/  letters and certificates (D-0169): kind and good-standing registries (registry.py), core
                         kinds (kinds.py), issue/withdraw/batches (service.py, tasks.py), PDF templates, portal
                         "My documents" (/portal/documents/), public check page (/check/), staff screens
src/open_ams/lists/      saved lists (D-0170): lists, folders, static rows, tags, bulk action runs (models.py); reading
                         with the reader's permissions and exports (service.py); bulk actions (actions.py); the
                         no-JavaScript editor (editor.py, static/lists/editor.js); staff screens (views.py,
                         wagtail_hooks.py)
src/open_ams/reports/    the report builder (D-0171): definitions and their checks (definition.py), compiling and
                         running them (engine.py), runs, exports, copies and the upgrade check (service.py,
                         check_reports command), background job (tasks.py), editor (editor.py, static/reports/),
                         staff screens (views.py, wagtail_hooks.py), PDF template; JSON and NDJSON output
                         (output.py; the layout itself in reporting/output.py); published reports (D-0173:
                         publishing.py, webhooks.py, staff screens in publish_views.py, attention.py);
                         standard reports (D-0174: standard.py, written by checks.py after migrate); the
                         staff dashboard (D-0175: tile registry and layouts in dashboard.py, home panel and
                         arrange screen in dashboard_views.py); reporting views for outside tools (D-0176:
                         outside.py, reporting_views command; dropped before and rebuilt after migrate)
src/open_ams/api/        the REST API (D-0172): /api/v1/ endpoints and token check (v1.py), API clients and calls
                         (models.py), tokens, rate limit (service.py), resources (resources.py), call log
                         (middleware.py), published report routes (reports.py, D-0173), staff screens (views.py,
                         wagtail_hooks.py)
src/open_ams/website/    the public website (D-0185, D-0186): page types, menus and footer (models.py), body blocks
                         (blocks.py), video embeds (embeds.py), the news feed (feeds.py), menu and footer tags
                         (templatetags/website.py), serving, search and the switch (views.py, urls.py), staff
                         screens; sitemap, robots.txt and sharing tags (seo.py, D-0188), what a request may see
                         (visibility.py), redirects only while on (middleware.py); members-only pages
                         (members_only.py) and the editor roles' page rights (roles.py; D-0189); form pages
                         (forms.py, spam.py, attention.py, notifications.py, retention.py; D-0190); the page
                         cache (cache.py) and image renditions at /media/images/ (media.py; D-0192); the
                         heading-order check and the page editor forms (headings.py, page_forms.py; D-0194)
src/open_ams/directory/  the member directory (D-0193): setting and opt-outs (models.py, forms.py), actor scopes
                         (access.py), search and values (service.py), layer searches (registry.py), portal page
                         and profile section (portal.py), the snippet (embed.py), the member-page panel (staff.py)
src/open_ams/setup/      first-run setup (D-0206): the association and the first staff account from the environment
                         after every migrate, or on the one-time screen at /setup/ (service.py, views.py, forms.py),
                         the setup_link command; the top layer of the import contract
src/open_ams/billing/    billing (v0.4); for now only the mocked bill-run screens of the staff-shell prototype
src/open_ams/core/static/vendor/  vendored front-end files (htmx), listed in REUSE.toml
src/open_ams_realtor/    the REALTOR® layer (Django app label `realtor`)
tests/                   pytest, mirrors src/
manage.py                Django commands (uv run python manage.py ...)
pyproject.toml, uv.lock  dependencies and tool settings (ruff, pytest, import-linter)
compose.dev.yaml         local PostgreSQL 18 and Mailpit for development and tests (Compose project `open-ams-dev`)
justfile                 everyday development commands (`just`; #112)
Dockerfile, .dockerignore the container image: web (gunicorn), worker and migrations (D-0023, D-0145)
deploy/compose/          the one-server install: compose.yaml, Caddyfile, env.example, backup.env.example,
                         mailpit.env.example (the `demo` profile's mail catcher, D-0179), install guide (D-0094)
deploy/compose/backup/   the backup service's image and its script, open-ams-backup (backup, list, restore; D-0146)
REUSE.toml, LICENSES/    licence data for `reuse lint` (D-0116, D-0124)
docs/                    plans, decisions, analysis (index: docs/README.md)
docs/plan/               one document per planning session, numbered
tools/check.sh           local gate
tools/dco-check.sh       DCO sign-off check (CI runs it on pull requests)
tools/compose-smoke.sh   starts deploy/compose with an image on https://localhost, checks it (backup and restore,
                         the demo mail catcher and its relay too), removes it
tools/webhook-catcher.py a local receiver that prints published-report webhook pushes and checks their signature
tools/load-test.sh       the load test: deploy/compose in a box the size of the minimum server, Locust against it
loadtest/                the Locust file (members, staff, website visitors) and the script that makes load-test
                         logins on demo data (D-0149, D-0195)
.github/                 CI and release workflows, PR template
LICENSE                  AGPL-3.0
CHANGELOG.md             release notes
SECURITY.md              vulnerability reporting and supported versions
ACCESSIBILITY.md         accessibility statement (GitHub shows it on the repository page)
```
