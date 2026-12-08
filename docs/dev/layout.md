# Where things are

The repository layout, one entry per folder or module. `AGENTS.md` keeps a one-line map; this page has the detail.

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

## What is built, module by module

The project scaffold is in place (packages, settings, the local gate), the background-job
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
