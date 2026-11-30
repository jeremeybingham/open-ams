# Architecture and stack

Session 2, 2026-11-27. The technical choices every module depends on. Questions are from
[`00-plan-for-the-plan.md`](00-plan-for-the-plan.md) section "Session 2"; the owner accepted every proposed answer
(2.1, 2.3 and 2.6 after the checks below). Decisions D-0015 to D-0023 in [`../decisions.md`](../decisions.md).

Builds on D-0001 (Django, PostgreSQL, Wagtail) and D-0012 (one install per association).

## Why Python, Django and Wagtail

D-0001 chose the stack; the reasons, for associations deciding whether to trust it (checked 2026-11-30):

- **Python** is one of the most widely used programming languages, and the main language of data work and AI tools.
  Google, Netflix, Spotify, Dropbox and NASA use it. It has been developed since 1991 and is looked after by the
  non-profit Python Software Foundation; a new version comes out each year and each gets five years of fixes. An
  association can find people who know it almost anywhere.
- **Django** is a web framework in Python, started in 2005 at a newspaper and run since 2008 by the non-profit Django
  Software Foundation. Instagram, Mozilla, Disqus and Eventbrite are built on it. It comes with logins, an admin,
  forms and protection against the common web attacks, and has a long record of handling security problems in the
  open. Its long-term support (LTS) versions get security fixes for about three years (6.2 LTS is due 2027-04, the
  target for v1.0; the release plan is under "Versions and upgrades" below).
- **Wagtail** is a content management system built on Django, started in 2014 by the agency Torchbox and now run by a
  core team from several companies. The UK National Health Service (NHS.uk), NASA's Jet Propulsion Laboratory, Google
  (blog.google) and the Mozilla Foundation run websites on it. Its LTS versions get about 18 months of fixes. open-ams
  uses it for the public website and as the staff screens' frame (D-0138).

All three are open source, have large communities and no single owner that could close them, so an association is
not tied to one company: any Python developer can work on its install.

## The shape in one picture

```
            browser (staff, members, public)
                         |
                 Caddy (TLS, proxy)            one server; on Kubernetes an ingress does this job
                         |
   +---------------------+----------------------+
   | web: Django + Wagtail (gunicorn)           |   one container image,
   |   staff: Wagtail admin + our views         |   two commands
   |   portal and website: templates + htmx     |
   |   API: /api/v1/ (OpenAPI)                  |
   +--------------------------------------------+
   | worker: Procrastinate (jobs and schedules) |
   +---------------------+----------------------+
                         |
                     PostgreSQL       data, job queue, search index, change history, sessions
                         |
              files: local disk or S3-compatible storage
```

No Redis, no search server, no message broker is needed on one server. Each is an option for larger installs only.

## Versions and upgrades (2.1)

State checked on 2026-11-27:

| Component | Now | LTS line | Support ends |
|---|---|---|---|
| Python | 3.15.0 (released 2026-10-09) | n/a | 3.14 until 2030-10 |
| Django | 6.1 (2026-08-05) | 5.2 LTS; **6.2 LTS due 2027-04** | 5.2: 2028-04; 6.2: 2030-04 |
| Wagtail | 8.1 (2026-11) | **7.4 LTS** (2026-05-05), Django 5.2/6.0, Python 3.10-3.14 | 7.4: 2027-11 |

Django is moving to one release a year from 2028 (versions named after the year, three supported at a time); 6.2 is
the last release called "LTS".

**Decision:** develop on the newest versions that work together (today Python 3.14, Django 6.0, Wagtail 7.4 LTS;
Python 3.15 once Wagtail supports it). The first release targets **Django 6.2 LTS** and the Wagtail LTS that supports
it. After that, move to each new Django LTS (or, from 2028, each yearly release before the previous one leaves
support) and Wagtail LTS within six months. CI tests the pinned versions; dependencies are pinned in `uv.lock`.

Why: no code ships before 2027, so starting on 5.2 would mean an upgrade before the first release; the newest
versions also give Django's tasks interface without a backport.

## Project layout (2.2)

One repository, two Python packages:

```
src/open_ams/            the core: one Django app per module
    people/  groups/  memberships/  requirements/  events/  billing/  accounting/  portal/  website/  ...
    jobs/                the job wrapper (2.6)
src/open_ams_realtor/    the REALTOR® layer, installable on its own, depends on open_ams
tests/                   pytest, mirrors src/
```

- The core never imports a layer. A layer extends the core through documented hooks (signals, registries, extra
  models linked to core models); session 3 defines those hooks.
- Both packages are built and tested together in this repo. Split into separate repositories only when layers made by
  others appear.
- A site's settings and `INSTALLED_APPS` decide which layers are on.

## Staff back office (2.3)

**Wagtail admin is the one staff shell.** It already serves the website editors, has a clean responsive look,
permissions by group, menus, listing and filter views, snippets, reports and audit logging. Our modules add:

- registered listings and edit views (Wagtail's `ModelViewSet` / snippets) for simple records;
- our own Django views inside the admin for the heavy work: the member page, bill runs, application queues, the
  renewal dashboard, event check-in.

Django's own admin is not used by staff (it may stay on for developers, off in production). A prototype early in the
build (session 10 places it) confirms that Wagtail's admin handles a dense member page and a bill run comfortably; if
it does not, the fallback is our own staff UI in the same templates and htmx style, keeping Wagtail admin for the
website only. The prototype (#22, D-0138) confirmed Wagtail admin: a 10,000-member list, the member page and a
mocked bill run each render in under 80 ms. Modules add panels to the member page through
`open_ams.people.staff.register_member_panel`.

## Front end (2.4)

**Server-rendered Django templates with htmx and a little Alpine.js** for the portal, the website and our staff
views. One language, fast first page loads, no API needed just to draw a screen, works on phones (D-0010). No
JavaScript build step at first; static files come from the packages (htmx and Alpine.js vendored, pinned). A build
step (for example for CSS) is added only when needed.

## API (2.5)

- A REST API with an **OpenAPI** document, for integrations (accounting hand-off, MLS and lockbox vendors, the
  association's own tools).
- **Django Ninja** (D-0172): a prototype of one endpoint in both found Ninja shorter (21 lines against 31) and
  complete without add-ons; DRF needed drf-spectacular and an extension to show its token scheme in OpenAPI.
- Versioned in the path from the first public endpoint (`/api/v1/`). Records leave the system by UUID (2.13).
- Authentication and scopes for API clients are planned in session 9 (9.14) and built in #79 (D-0172): bearer
  tokens of named API clients, access per resource, the client's own field policy and record scopes.

## Background jobs and schedules (2.6)

Checked 2026-11-27:

- Django 6.0 added a tasks interface (`django.tasks`) but ships no production worker. The database backend for it
  (`django-tasks` / `django-tasks-db`) is still marked beta and asks users to pin versions. It has no repeating
  schedules.
- **Procrastinate** (3.x) is a mature PostgreSQL-backed queue with a Django app, retries, locks and periodic
  (cron-like) tasks. It does not plug into `django.tasks`.
- Celery needs Redis or another broker plus a beat process.

**Decision:** Procrastinate, called only through a thin wrapper in `open_ams.jobs` (enqueue, schedule, the task
decorator). No module imports Procrastinate directly, so the queue can move to `django.tasks` once a production-grade
database backend exists. The queue lives in the install's own PostgreSQL database; workers run the same container
image with a different command (`manage.py worker`). Built in #13; its details are D-0128.

## Cache and sessions (2.7)

Sessions in the database (Django's default). Cache in local memory per process on one server. Redis or Valkey is an
optional setting for larger installs (several web containers), not required.

## Search (2.8)

PostgreSQL full-text search: Wagtail's database search backend for site pages, Django's `SearchVector` and trigram
indexes (`pg_trgm`) for finding members by name, email, member number or license number. A search service
(OpenSearch, Algolia) only if a real limit shows up at 50,000 members.

## Files (2.9)

Through Django's storage interface (`STORAGES`): local disk on one server, S3-compatible storage (`django-storages`)
on Kubernetes or when the owner prefers. Private files (member documents, invoices) are never served by a public URL;
they go through a permission-checked view or a short-lived signed URL.

## PDFs (2.10)

**WeasyPrint** renders invoices, receipts, certificates and letters from HTML templates. It needs Pango and related
system libraries in the container image (2.15); this is the one notable non-Python dependency. Large batches (a
whole bill run) render in background jobs.

## Change history (2.11)

**django-pghistory**: PostgreSQL triggers record every insert, update and delete on tracked tables, including bulk
updates and raw SQL, with who did it and from where (request context). The member page shows this history; session 9
sets how long it is kept. Wagtail's own audit log stays on for admin actions.

## Money, dates and time (2.12)

- Money is `Decimal` with 2 places (`DecimalField(max_digits=12, decimal_places=2)`), rounding half up, never float.
  One currency per install, set in settings (USD by default, D-0014).
- Times are stored in UTC (`USE_TZ = True`). The association's time zone (a setting) is used for display, deadlines,
  "due by" dates and schedules. Dates without a time (dues periods, expiry dates) are plain `DateField`s.
- The fiscal year start is a setting; billing and reporting periods use it (session 5 details). Built in #99
  (D-0177): `OPEN_AMS_OPERATING_YEAR_START` (`MM-DD`, default `01-01`), read through `open_ams.years`.

## Keys and identifiers (2.13)

- Integer primary keys inside the database.
- A readable member number per person (format a setting; the REALTOR® layer also stores the NRDS ID).
- A UUID on records that leave the system (API, webhooks, exported files, links in email), so internal IDs never
  leak and imports can match records.

## Code quality (2.14)

- `ruff` for lint and format; `pytest` with `pytest-django` and `factory_boy` factories; coverage reported.
- Playwright browser tests for the key journeys (join, renew and pay, register for an event, staff bill run).
- Type checking (mypy with django-stubs, or pyright) is added once the base models settle.
- `tools/check.sh` runs all of it locally; CI runs the same script (session 10).

## Container image and serving (2.15)

- One image for web and worker; the command picks the role (`gunicorn ...` or the Procrastinate worker).
- A slim Debian-based Python image (WeasyPrint's libraries rule out a distroless image; they are named in the
  Dockerfile). Runs as a non-root user.
- Static files are served by **WhiteNoise** from the web container. On one server **Caddy** sits in front for TLS;
  on Kubernetes an ingress does the same.
- Session 9 covers the compose file, Kubernetes manifests, backups and upgrades.

## What stays from the research stack (2.16)

| Research | Kept? |
|---|---|
| Celery + Redis, Celery Beat | No: Procrastinate on PostgreSQL (2.6) |
| Redis cache | Optional for larger installs (2.7) |
| Elasticsearch / Algolia | No: PostgreSQL search (2.8) |
| SendGrid / Postmark | Not as a dependency: email goes through Django's email backend, so any SMTP or API provider fits (session 6) |
| Stripe | Session 5 (payments) |
| WeasyPrint | Yes (2.10) |

## Footprint of one install (carried from D-0012)

Estimate, to be measured on the skeleton: a web container with 2 to 3 gunicorn workers (about 150 MB each), one
worker container (about 150 MB), plus the association's database on a shared PostgreSQL server. Roughly **0.5 to
1 GB of memory per install** before PostgreSQL. That fits one-install-per-association: a 4 GB server holds a few
small associations. Session 9 sets the numbers for the hosted option from the measurement.

Measured on the skeleton (#31, [`../load-test.md`](../load-test.md), D-0151): about 350 MB at rest and 470 MB after
the peak hour before PostgreSQL, which adds about 130 MB.

## Open questions

None left open by the owner in this session. Carried to later sessions:

| Question | Session | Proposed default |
|---|---|---|
| DRF or Django Ninja | build (first endpoint) | prototype both on one endpoint, pick the simpler (done: Ninja, D-0172) |
| Does Wagtail admin carry a dense member page and a bill run? | 10 (prototype placement) | yes; fallback is our own staff UI |
| Source-file license headers; license of separately published layers and plugins | 10 | SPDX header `AGPL-3.0-or-later` on every file; layers in this repo AGPL too |
| Move the job wrapper to `django.tasks` | when a production database backend exists | keep Procrastinate until then |
