# Decision log

One entry per decision, newest last. A decision is changed by a new entry that supersedes it ("Supersedes D-00NN");
the old entry stays and gets "Superseded by D-00NN" added to its status. Questions still open live in the session
documents in `plan/`, not here.

| ID | Date | Decision | Decided by | Status |
|---|---|---|---|---|
| D-0001 | 2026-11-27 | Django, PostgreSQL, Wagtail | owner | accepted |
| D-0002 | 2026-11-27 | Core modules plus industry layers; REALTOR® layer first | owner | accepted |
| D-0003 | 2026-11-27 | Self-installed open source first; hosted multi-association option possible | owner | accepted |
| D-0004 | 2026-11-27 | Plan for a generic association, no pilot yet | owner | accepted |
| D-0005 | 2026-11-27 | No NAR M1 access: build against the schema | owner | accepted |
| D-0006 | 2026-11-27 | Integrate with existing tools; accounting is a thin layer | owner | accepted |
| D-0007 | 2026-11-27 | Plan in markdown, session by session, with this log | owner | accepted |
| D-0008 | 2026-11-27 | Product definition, users (staff first) and the one-year goal | owner | accepted |
| D-0009 | 2026-11-27 | Design for 100 to 10,000 members; works at 50,000 | owner | accepted |
| D-0010 | 2026-11-27 | Out of scope: ledger, email marketing engine, LMS, native apps, workflow builder, forums; sites work on phones | owner | accepted |
| D-0011 | 2026-11-27 | AGPL-3.0, everything open, DCO sign-off (no CLA) | owner | accepted |
| D-0012 | 2026-11-27 | One install per association; no tenant concept in the code | owner | accepted |
| D-0013 | 2026-11-27 | Repository private until plan and skeleton; keep the name open-ams for now | owner | accepted |
| D-0014 | 2026-11-27 | English only but translatable; US only without hard-coding the US | owner | accepted |
| D-0015 | 2026-11-27 | Develop on the newest Django/Wagtail/Python; first release on Django 6.2 LTS; new LTS within six months | owner | accepted |
| D-0016 | 2026-11-27 | One repo: `open_ams` package plus `open_ams_realtor` layer package | owner | accepted |
| D-0017 | 2026-11-27 | Wagtail admin is the staff shell; server-rendered templates with htmx and Alpine.js | owner | accepted |
| D-0018 | 2026-11-27 | Versioned REST API with OpenAPI; DRF or Ninja by prototype | owner | accepted |
| D-0019 | 2026-11-27 | Procrastinate on PostgreSQL for jobs and schedules, behind `open_ams.jobs` | owner | accepted |
| D-0020 | 2026-11-27 | No required services beyond PostgreSQL: DB sessions, PostgreSQL search, Django storage, optional Redis | owner | accepted |
| D-0021 | 2026-11-27 | Data conventions: pghistory, Decimal money, UTC + association time zone, integer keys + UUIDs outside | owner | accepted |
| D-0022 | 2026-11-27 | ruff, pytest with factories, Playwright; type checking later | owner | accepted |
| D-0023 | 2026-11-27 | One container image for web and worker; WeasyPrint; WhiteNoise; Caddy in front | owner | accepted |
| D-0024 | 2026-11-27 | Modules are Django apps; dependencies only downward, checked by import-linter | owner | accepted |
| D-0025 | 2026-11-27 | Layers extend the core only through extension points (linked models, registries, signals, templates) | owner | accepted |
| D-0026 | 2026-11-27 | Custom fields: JSON field per record plus a field definitions table | owner | accepted |
| D-0027 | 2026-11-27 | Separate Person and Organization; Relationship with role and dates; contact points as child tables | owner | accepted |
| D-0028 | 2026-11-27 | One generic Group with types, positions and terms; only persons are group members | owner | accepted |
| D-0029 | 2026-11-27 | Federation in the core: associations are Organizations; primary/secondary memberships; person or organization holds a membership | owner | accepted |
| D-0030 | 2026-11-27 | Duplicates flagged by matching rules, merged by staff; histories kept, UUID redirects | owner | accepted |
| D-0031 | 2026-11-27 | A person has at most one login (email); staff are persons | owner | accepted |
| D-0032 | 2026-11-27 | One import framework with mapping, test run and report, built early | owner | accepted |
| D-0033 | 2026-11-27 | Editable code lists are data; lists that drive logic are code with data labels | owner | accepted |

## D-0001: Django, PostgreSQL, Wagtail

- **Decision:** The application is built with Django on PostgreSQL. The public website and content management use
  Wagtail.
- **Reason:** Owner's brief. A mature, well-documented stack with a large ecosystem; Wagtail gives a CMS on the same
  data and logins.
- **Open within it:** versions, the staff UI (Wagtail admin or not), jobs, search, API (session 2).

## D-0002: Core modules plus industry layers

- **Decision:** The core is a set of modules; the proposed list is people, groups, accounting, events, memberships
  and requirements tracking. Industry needs are added by optional layers on top. The first layer is for REALTOR®
  associations and uses the NAR M1 schema in the repo (`M1_Schema_Complete.md`, `m1_schema.json`).
- **Reason:** Owner's brief. The core stays useful to any association; the realtor layer is the first market.
- **Open within it:** the final module list, how layers extend the core (session 3).

## D-0003: Deployment model

- **Decision:** The main model is open source that each association installs and runs itself. A hosted service
  running several associations on shared hardware is a possible later deployment option, not the only one; the
  design must not rule it out. It runs on one capable server for a small association and on Kubernetes when larger.
- **Reason:** Owner's answer, 2026-11-27.
- **Open within it:** how tenants are separated (question 1.7), license (1.5), single-server and Kubernetes details
  (session 9).

## D-0004: Plan for a generic association

- **Decision:** No pilot association yet. Plan for a generic small to mid-size association.
- **Reason:** Owner's answer, 2026-11-27.
- **Open within it:** the size range (question 1.3); when to look for a pilot (10.5).

## D-0005: No NAR M1 access for now

- **Decision:** There are no M1 API credentials or sandbox. M1 work is designed and built against the schema in the
  repo.
- **Reason:** Owner's answer, 2026-11-27.
- **Open within it:** how to get access, a mock M1 server, file exchange, partner vendor (session 8).

## D-0006: Integrate with existing tools

- **Decision:** open-ams connects to the tools associations already use instead of replacing them. Accounting is a
  thin layer over QuickBooks, Sage 50 (formerly Peachtree) or similar, not a general ledger. The owner's accountant
  helps with the accounting session.
- **Reason:** Owner's answer, 2026-11-27.
- **Open within it:** where the AMS stops and the accounting package starts, which packages first (session 5);
  bulk email build or sync (6.9).

## D-0007: How we plan

- **Decision:** Planning is done in sessions following `plan/00-plan-for-the-plan.md`. Each session writes one
  markdown document in `docs/plan/` and adds its decisions here.
- **Reason:** Owner's brief and answer, 2026-11-27.

## D-0008: Product definition

- **Decision:** open-ams is an "open-source AMS for small and mid-size associations, with a complete REALTOR®
  association layer". Its users are association staff, members, brokers and office managers, committee volunteers
  and the public; staff come first. Success in a year: one association could run on it for a full renewal cycle.
- **Reason:** Owner accepted the proposed answers to 1.1, 1.2 and 1.13, session 1, 2026-11-27
  ([`plan/03-product.md`](plan/03-product.md)).

## D-0009: Size

- **Decision:** Designed for 100 to 10,000 members; still works at 50,000 on bigger hardware.
- **Reason:** Owner, question 1.3, 2026-11-27. The largest associations have about 55,000 members.

## D-0010: Out of scope

- **Decision:** No general ledger, email marketing engine, LMS, native mobile apps, general workflow builder or
  forums. open-ams connects to tools that do these. No separate mobile app, but the sites work on phones and tablets:
  the member portal and website are designed phone first; the staff back office is designed for desktop and stays
  usable on a phone or tablet.
- **Reason:** Owner, question 1.4, 2026-11-27. Keeps a small team on what associations judge an AMS by
  (`plan/02` section 1).

## D-0011: License and contributions

- **Decision:** The application is AGPL-3.0 (`LICENSE` in the repo). Everything stays open, including a possible
  hosted service. Contributors sign off commits with the Developer Certificate of Origin (`git commit -s`); there is
  no contributor license agreement.
- **Reason:** Owner, questions 1.5 and 1.6, 2026-11-27. AGPL stops a competitor hosting a closed copy; the DCO keeps
  contributing easy. Accepted cost: without a CLA the code cannot later be relicensed or sold closed.
- **Open within it:** source-file headers and the license of separately published layers or plugins (session 2 or
  10); a DCO check in CI (session 10).

## D-0012: Tenancy

- **Decision:** One install per association: its own PostgreSQL database (several may share a server) and its own app
  containers. The application has no tenant concept. A hosted service is an operations layer (session 9). A group of
  locals run by one staff is handled by the federation model (session 3), not by tenancy.
- **Reason:** Owner, questions 1.7 and 1.8, 2026-11-27. Simplest code, strong isolation, per-association backup,
  restore and upgrade.
- **Open within it:** memory footprint per install (session 2).

## D-0013: Repository visibility and name

- **Decision:** The repository stays private until the plan and a working skeleton exist. The name open-ams stays for
  now and is checked again (including a US trademark search) before going public.
- **Reason:** Owner, questions 1.9 and 1.10, 2026-11-27. A first check found no association software using the name;
  near clashes are listed in `plan/03-product.md`.

## D-0014: Languages and countries

- **Decision:** English only at first, with every user-facing string marked for translation from the start. United
  States only at first, without hard-coding the US where a setting would do (address country, currency, time zone).
- **Reason:** Owner, questions 1.11 and 1.12, 2026-11-27. Marking strings is cheap in Django; retrofitting is not.

## D-0015: Versions and upgrades

- **Decision:** Develop on the newest Python, Django and Wagtail that work together (2026-11-27: Python 3.14,
  Django 6.0, Wagtail 7.4 LTS). The first release targets Django 6.2 LTS (due 2027-04) and the Wagtail LTS that
  supports it. After that, move to each new Django LTS (from 2028, each yearly release) and Wagtail LTS within six
  months. Dependencies pinned in `uv.lock`.
- **Reason:** Owner accepted the proposed answer to 2.1, session 2, 2026-11-27 ([`plan/04-architecture.md`](plan/04-architecture.md)). No code ships before 2027, so starting on Django 5.2 would force an upgrade
  before the first release.

## D-0016: Project layout

- **Decision:** One repository with two Python packages: `open_ams` (one Django app per core module) and
  `open_ams_realtor` (the REALTOR® layer, installable on its own, depends on the core). The core never imports a
  layer. Separate repositories only when layers made by others appear.
- **Reason:** Owner accepted the proposed answer to 2.2, session 2, 2026-11-27 ([`plan/04-architecture.md`](plan/04-architecture.md)).

## D-0017: Staff shell and front end

- **Decision:** Wagtail admin is the one staff shell, with our own views inside it for the heavy work; Django admin
  is not used by staff. Portal, website and staff views are server-rendered Django templates with htmx and a little
  Alpine.js, no JavaScript build step at first. An early prototype confirms Wagtail admin carries the member page and
  a bill run; the fallback is our own staff UI in the same style.
- **Reason:** Owner accepted the proposed answers to 2.3 and 2.4, session 2, 2026-11-27 ([`plan/04-architecture.md`](plan/04-architecture.md)). One staff interface with permissions already built; one language;
  fast pages that work on phones (D-0010).

## D-0018: API

- **Decision:** A REST API with an OpenAPI document, versioned in the path from the first public endpoint
  (`/api/v1/`). Django REST Framework or Django Ninja is chosen by a prototype on the first endpoint.
- **Reason:** Owner accepted the proposed answer to 2.5, session 2, 2026-11-27 ([`plan/04-architecture.md`](plan/04-architecture.md)).

## D-0019: Background jobs and schedules

- **Decision:** Procrastinate (PostgreSQL-backed queue with periodic tasks), called only through a thin wrapper in
  `open_ams.jobs`. The queue lives in the install's own database. Move to Django's `django.tasks` interface once a
  production-grade database backend exists.
- **Reason:** Owner accepted the proposed answer to 2.6, session 2, 2026-11-27 ([`plan/04-architecture.md`](plan/04-architecture.md)). Checked 2026-11-27: `django.tasks` has no production worker, its database
  backend is beta and has no schedules; Procrastinate is mature and needs no Redis; Celery needs a broker and beat.

## D-0020: Supporting services

- **Decision:** PostgreSQL is the only required service. Sessions in the database, local-memory cache (Redis or
  Valkey optional for larger installs), PostgreSQL full-text and trigram search (a search service only if a real
  limit shows up), files through Django's storage interface (local disk or S3-compatible), email through Django's
  email backend (any provider). From the research stack, Celery, Celery Beat and Elasticsearch/Algolia are dropped.
- **Reason:** Owner accepted the proposed answers to 2.7, 2.8, 2.9 and 2.16, session 2, 2026-11-27 ([`plan/04-architecture.md`](plan/04-architecture.md)). Fewest moving parts per install (D-0012).

## D-0021: Data conventions

- **Decision:** django-pghistory records every change to tracked tables (triggers, so bulk updates too). Money is
  `Decimal` with 2 places, rounding half up, one currency per install. Times stored in UTC, shown and scheduled in the
  association's time zone; fiscal year start is a setting. Integer primary keys inside; a readable member number;
  UUIDs on records that leave the system.
- **Reason:** Owner accepted the proposed answers to 2.11, 2.12 and 2.13, session 2, 2026-11-27 ([`plan/04-architecture.md`](plan/04-architecture.md)).

## D-0022: Code quality tools

- **Decision:** ruff (lint and format), pytest with pytest-django and factory_boy, coverage, Playwright for key
  journeys. Type checking is added once the base models settle. `tools/check.sh` runs it all.
- **Reason:** Owner accepted the proposed answer to 2.14, session 2, 2026-11-27 ([`plan/04-architecture.md`](plan/04-architecture.md)).

## D-0023: Container image and serving

- **Decision:** One image for web and worker (the command picks the role), slim Debian-based, non-root, with
  WeasyPrint and its system libraries for PDFs. WhiteNoise serves static files; Caddy in front on one server, an
  ingress on Kubernetes.
- **Reason:** Owner accepted the proposed answers to 2.10 and 2.15, session 2, 2026-11-27 ([`plan/04-architecture.md`](plan/04-architecture.md)). WeasyPrint's libraries are the one notable non-Python dependency.

## D-0024: Modules and their dependencies

- **Decision:** A module is one Django app in `open_ams` with its own models, settings, permissions and
  templates. Dependencies point only downward (people at the bottom, then groups, memberships, requirements, then
  events and billing/accounting) plus the platform pieces. import-linter contracts in `tools/check.sh` enforce the
  order and that `open_ams` never imports a layer. A module reacts to modules above it only through signals or
  registries.
- **Reason:** Owner accepted the proposed answer to 3.1, session 3, 2026-11-27 ([`plan/05-modules-and-data-model.md`](plan/05-modules-and-data-model.md)). A test keeps the structure from eroding as the code grows.

## D-0025: Layers and extension points

- **Decision:** A layer is a separate package of Django apps that extends the core only
  through documented extension points: extra models linked to core records, registries (membership types,
  requirement rule types, reports, import mappings, member page panels, menu items) in the style of Wagtail hooks in
  `open_ams.core.hooks`, lifecycle signals, and template overrides. A layer never edits core tables. A missing
  extension point is added to the core, not worked around.
- **Reason:** Owner accepted the proposed answer to 3.2, session 3, 2026-11-27 ([`plan/05-modules-and-data-model.md`](plan/05-modules-and-data-model.md)). Keeps the core clean and lets layers upgrade with it.

## D-0026: Custom fields

- **Decision:** Records staff can extend have a `custom` JSON field, described by a field definitions
  table (record kind, key, label, type, choices, required, visibility, order). Values are validated against the
  definitions on every way in (form, import, API). GIN index on the field; optional expression indexes for
  searchable fields. Layers use real columns on their own models, not custom fields.
- **Reason:** Owner accepted the proposed answer to 3.3, session 3, 2026-11-27 ([`plan/05-modules-and-data-model.md`](plan/05-modules-and-data-model.md)).

## D-0027: People, organizations and contact data

- **Decision:** Person and Organization are separate tables. Relationship joins
  them with a role (code list), start and end dates and a primary flag; history is kept. An Organization has a kind
  (company, office, association, other) and an optional parent (branch → main office). Emails, phones and addresses
  are child tables, one row per item, owned by a person or an organization (database check: exactly one), with a
  type, a preferred flag and opt-outs. Names are stored in full; outside length limits are checked only when sending.
- **Reason:** Owner accepted the proposed answers to 3.4 and 3.5, session 3, 2026-11-27 ([`plan/05-modules-and-data-model.md`](plan/05-modules-and-data-model.md)). Matches the Person + Office + Role pattern from the research and the M1 child tables.

## D-0028: Groups

- **Decision:** One generic Group with a type from a code list (committee, board, chapter, interest group and so
  on), an optional parent and active dates. Group membership holds a person, a position (code list) and a term with
  dates; past terms stay. Only persons are group members; offices and companies are Organizations.
- **Reason:** Owner accepted the proposed answer to 3.6, session 3, 2026-11-27 ([`plan/05-modules-and-data-model.md`](plan/05-modules-and-data-model.md)).

## D-0029: Federation and membership holders

- **Decision:** Federation is in the core. Parent and sibling associations are
  Organizations of kind "association" linked by parent; a setting names this install's association. A membership is
  primary or secondary, with a given association (details in session 4); dues collected for other bodies are billing
  (session 5). A membership belongs to a person or an organization; households only when a user needs them.
- **Reason:** Owner accepted the proposed answers to 3.7 and 3.8, session 3, 2026-11-27 ([`plan/05-modules-and-data-model.md`](plan/05-modules-and-data-model.md)). Many industries are federated (`plan/02` section 5); the REALTOR® layer then becomes mostly data and adapters.

## D-0030: Duplicates and merge

- **Decision:** Matching rules (trigram name similarity, same email, phone, license or member number;
  thresholds are settings) flag likely pairs from a scheduled job and from imports. Nothing merges automatically:
  staff with the merge permission choose the survivor and the values to keep. Child records move to the survivor,
  both histories stay readable, the merge is recorded, the losing UUID redirects, and a signal lets layers react.
- **Reason:** Owner accepted the proposed answer to 3.9, session 3, 2026-11-27 ([`plan/05-modules-and-data-model.md`](plan/05-modules-and-data-model.md)).

## D-0031: Logins

- **Decision:** Not every person is a user. A Person has at most one Django user (one-to-one), who logs in with
  an email address; a custom user model from the first migration. Staff are persons too. MFA, SSO and API clients in
  session 9.
- **Reason:** Owner accepted the proposed answer to 3.10, session 3, 2026-11-27 ([`plan/05-modules-and-data-model.md`](plan/05-modules-and-data-model.md)).

## D-0032: Import framework

- **Decision:** One import framework for incumbents' exports, M1 files and other lists: upload, map
  columns (saved and layer-registered mappings), a test run that writes nothing, the run as a background job, and a
  downloadable report. Records match by UUID, member number or a chosen key; imports are recorded. Built early.
  Whether it builds on django-import-export is decided when it is built.
- **Reason:** Owner accepted the proposed answer to 3.11, session 3, 2026-11-27 ([`plan/05-modules-and-data-model.md`](plan/05-modules-and-data-model.md)). Every new user starts with an import.

## D-0033: Code lists

- **Decision:** Lists staff may change (member types, event types, group types, positions, relationship
  roles, contact types) are tables with code, label, order and active flag; layers add entries by data migration.
  Lists that drive logic (lifecycle states, rule types, payment states) are Python enums whose labels staff may
  rename.
- **Reason:** Owner accepted the proposed answer to 3.12, session 3, 2026-11-27 ([`plan/05-modules-and-data-model.md`](plan/05-modules-and-data-model.md)).
