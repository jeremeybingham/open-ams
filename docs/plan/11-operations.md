# Deployment, security, privacy and operations

Session 9, 2026-11-27. How open-ams runs, from one server to Kubernetes, and how data is kept safe. Questions 9.1 to
9.12 are from [`00-plan-for-the-plan.md`](00-plan-for-the-plan.md) section "Session 9"; 9.13 to 9.17 are the items
earlier sessions left for this one. The owner accepted every proposed answer. Decisions D-0094 to D-0110 in
[`../decisions.md`](../decisions.md).

Builds on D-0003 (deployment model), D-0012 (one install per association), D-0019 (jobs through `open_ams.jobs`),
D-0020 (PostgreSQL the only required service), D-0021 (Decimal, UTC), D-0022 and 2.15 in
[`04-architecture.md`](04-architecture.md) (one image, Caddy, WhiteNoise), D-0031 (logins), D-0052 (hosted card fields),
D-0062 and D-0066 (message records, topics), D-0069 (work queue), D-0070 (reporting catalogue), D-0078 (MFA for
staff), D-0081 (published reports and API tokens), D-0084 (M1 access codes).

Read for this session: [`02-what-a-competitive-ams-needs.md`](02-what-a-competitive-ams-needs.md) section 3,
[`03-product.md`](03-product.md) (tenancy), [`04-architecture.md`](04-architecture.md).

## What we found out

Checked 2026-11-27:

- **PCI DSS SAQ A** (v4.0.1, in force since 2025-03-31): requirements 6.4.3 (payment page scripts) and 11.6.1
  (change and tamper detection) were removed from SAQ A. In their place is an eligibility criterion: the merchant
  confirms its site "is not susceptible to attacks from scripts" that could affect its e-commerce systems. The PCI
  SSC FAQ says the techniques of 6.4.3 and 11.6.1 are ways to meet it. Assessors differ on whether this covers only
  the page that hosts the payment frame or the whole site. Sources: the
  [PCI SSC FAQ](https://pcisecuritystandards.org/faq/articles/Frequently_Asked_Question/how-does-an-e-commerce-merchant-meet-the-saq-a-eligibility-criteria-for-scripts),
  the [PCI SSC blog](https://blog.pcisecuritystandards.org/faq-clarifies-new-saq-a-eligibility-criteria-for-e-commerce-merchants).
- **PostgreSQL 19** was released on 2026-11-19
  ([announcement](https://postgresql.org/about/news/postgresql-19-released-3449)). **CloudNativePG** is at 1.30
  (2026-07), whose default image is PostgreSQL 18
  ([announcement](https://www.postgresql.org/about/news/cloudnativepg-1300-released-3337/)).

## Single server (9.1)

The reference install for a small association:

- **Docker Compose** with four services: `web` (gunicorn), `worker` (the Procrastinate worker, same image),
  `db` (PostgreSQL) and `caddy` (TLS with automatic certificates, reverse proxy). Named volumes for the database,
  media files and Caddy's certificates. One `.env` file holds the settings.
- **Minimum size:** 2 CPUs, 4 GB of memory, 40 GB of disk; measured by the load test (9.11) on the skeleton
  ([`../load-test.md`](../load-test.md), D-0151).
- **PostgreSQL 18** is the supported version at the start; 19 is added once CloudNativePG supports it, so both
  deployment paths run the same version. Supported versions are listed in the release notes.
- The compose file and an install guide live in the repo (`deploy/compose/`). An association can use an outside
  PostgreSQL server instead of the `db` service.
- **Built (#28, [D-0145](../decisions.md)):** a fifth, one-off `migrate` service runs the migrations before `web`
  and `worker` start; the image adds WeasyPrint only once something makes PDFs. Install guide:
  [`deploy/compose/README.md`](../../deploy/compose/README.md).

## Kubernetes (9.2)

- A **Helm chart** in the repo (`deploy/helm/`): web and worker Deployments, a migration Job run as a Helm
  pre-upgrade hook, an Ingress, a scheduled Job for backups where needed, and settings from a Secret.
- **Database: either option, both documented.** A cloud-managed PostgreSQL (RDS, Cloud SQL, Azure) by connection
  string, or **CloudNativePG** run by the same team. The chart does not install a database.
- Files on S3-compatible storage (2.9). Several web pods need the optional Redis or Valkey cache (2.7).
- No feature depends on Kubernetes (`02` section 3).

## Hosted option (9.3)

Following D-0012 (one install per association):

- One **namespace, database and database user per association**, on shared PostgreSQL servers (one CloudNativePG
  cluster or managed server holds many association databases).
- One **fleet upgrade script** runs the same release on every association in order, stops at the first failed
  migration and reports.
- Per-association domains and certificates through the ingress; per-association backups and restore (9.4).
- This is an **operations kit** (scripts and chart values), not a feature of the application. It is built only if
  the hosted service goes ahead.

## Backups and restore (9.4)

- **One server:** a nightly `pg_dump` (custom format) of the database plus a copy of the media files, encrypted
  (age or GPG key held by the association), sent to S3-compatible storage off the server. Kept 30 days of dailies
  and 12 monthlies by default (settings).
- **Kubernetes:** WAL archiving to object storage (CloudNativePG's backup, or the cloud's own) for **point-in-time
  recovery**, plus the same nightly logical dump for single-database restores.
- **Restore** is a documented procedure with a script; the docs ask the association to run a test restore every
  quarter, and the script reports the row counts of key tables so the test is checkable.
- The backup job's last success shows on the staff dashboard; a missed night goes to the work queue (D-0069).
- **Files in a bucket (#132, D-0192):** with `OPEN_AMS_S3_BUCKET` the uploaded files are not on the volume, so the
  nightly backup holds the database only; the install guide asks for the bucket's own versioning or a nightly copy.
- **Built (#29, D-0146):** the `backup` and `restore` Compose services (`deploy/compose/backup/`), age and rclone;
  the test restore compares every table's row count with the backup; until the dashboard and work queue exist
  (v0.2), a missed backup is a logged error and a metric (`OPEN_AMS_BACKUP_CHECK`).

## Upgrades (9.5)

- **Migrations that need no downtime:** add a column nullable or with a default, fill it in a background job,
  then add the constraint in a later release; never rename or drop in the same release that stops using a column.
  The rule goes into the contributing guide and is checked in review.
- **Never a manual SQL step.** Everything an upgrade needs is a migration or a management command the migration
  Job runs.
- **Release notes** list every migration, anything slow on large tables, and settings that changed.
- **Supported paths:** each minor version to the next, and one LTS line to the next. Skipping versions means
  stepping through them.

## Monitoring (9.6)

- **Logs:** structured JSON to standard output, with a request ID and the user ID (never personal data in log
  lines).
- **Metrics:** a Prometheus `/metrics` endpoint (requests, latency, job queue depth and failures, outbound
  delivery failures), protected by a token or kept off the public ingress.
- **Health:** `/healthz` (process up) and `/readyz` (database reachable, migrations applied) for Compose and
  Kubernetes checks.
- **Errors:** an optional Sentry-compatible service (Sentry, GlitchTip) by setting, with personal data scrubbed.
- **Job health in the app:** failed and stuck jobs appear in the staff work queue, so a small association without
  a monitoring stack still sees them.
- **Built (#27, [D-0144](../decisions.md)):** logs go to standard error rather than standard output, so command
  output stays clean; `/metrics` is off until a token is set; the settings are in the settings docstring.

## Security (9.7)

From the first release:

- **Passwords:** at least 12 characters, checked against a breached-password list (the k-anonymity range API, or a
  local list when offline); no forced rotation. MFA required for staff (D-0078).
- **Lockout and rate limits:** repeated failed logins slow down and then lock the account for a while (counts are
  settings); rate limits on login, password reset, code login and the API.
- **Sessions:** staff sessions end after 8 hours or 30 minutes idle; member sessions last 2 weeks. All settings.
  Secure, HttpOnly, SameSite cookies; sessions ended on password change.
- **Headers:** HSTS, a Content Security Policy (Django 6.0's built-in CSP support), frame and referrer policies.
  Built in #26; the details are in D-0143.
- **Scanning in CI:** dependency audit (pip-audit), container image scan, secret scan. Updates are made
  by hand, with no automated update pull requests (D-0197).
- **`SECURITY.md`** with private reporting through GitHub security advisories, a response target and supported
  versions.
- Admin actions and logins are recorded in the audit trail (2.11 and Wagtail's audit log).

## Personal data (9.8)

- **Sensitive fields:** the reporting catalogue (D-0070) marks fields as sensitive: birth date, gender,
  demographics (race, ethnicity), languages where self-identified, military service, private notes, ethics case
  notes (D-0093). Seeing a sensitive field needs a separate permission, everywhere: member page, lists, reports,
  exports and the API. Layers mark their own fields.
- **Stored only when used:** sensitive fields are off by default; an association turns on the ones it collects.
- **Encryption:** full-disk encryption of the server and encrypted backups (9.4); TLS everywhere, including to the
  database. No per-column encryption in the application.
- **Member data export:** a member can download their own data as JSON from the portal (profile, memberships,
  invoices and payments, events, credits, messages sent to them).
- **Deletion:** staff handle a deletion request by **anonymising** the person (name, contact points, sensitive
  fields and free text cleared, a placeholder name set); money records, memberships and history stay linked to the
  anonymised record, because the accounting and remittance records must stay whole. The request and its handling
  are logged.
- **Retention** defaults are in 9.15.

## Payment cards (9.9)

- Card data never touches our servers: hosted pages or the processor's frames only (D-0052, D-0089).
- To keep the association eligible for **SAQ A** under the new script criterion, pages that hold a payment frame
  send a strict CSP and load only scripts we ship with **subresource integrity**; the rest of the site sends a
  CSP too, so the whole-site reading of the criterion is met as far as the app goes.
- The docs give an association a short SAQ A walk-through (what the app does, what they must confirm, such as
  their own site changes and their processor's attestation). Checked again against current PCI SSC guidance
  before the payments release.

## Testing and CI (9.10)

- **GitHub Actions** runs `tools/check.sh` (ruff, pytest) against a real PostgreSQL service container; import-linter
  (D-0024) and the migration checks run there too.
- **Playwright** tests for the key journeys (join, renew and pay, register for an event, staff bill run).
- An **invented demo data generator** from the first models: a management command that builds an association of
  any size with members, offices, invoices and events. It is also the load-test data (9.11) and the demo site's data. Built in #21 as
  `manage.py demo_data` (D-0137).
- **Release builds:** a tag builds the image, scans it, signs it (cosign) and publishes it to GHCR with an SBOM; built in #30 for the app and the backup image (D-0147).

## Load target (9.11)

On the minimum server (2 CPUs, 4 GB), with 10,000 members of demo data:

- **5,000 payments and 20,000 portal logins in one day**, bunched as at the end of December (a peak hour of a
  fifth of the day).
- **95% of pages in under 500 ms** at that peak; a 10,000-invoice bill run finishes in under an hour in the
  background without slowing pages past the target.
- Run with a load tool (Locust) against the skeleton and again before each release with money in it. If the
  minimum server misses it, the minimum size changes, not the target.

## SOC 2 (9.12)

Not now; not before there are hosted customers. The audit trail, access logs, change history and the documented
backup, restore and upgrade procedures keep it possible later.

## Permissions model (9.13)

Three levels, all through one permission service:

- **Action permissions and roles:** each module defines permissions per action (view people, edit people, issue
  invoice, void, refund, write off, close a deposit batch, merge, publish a report, see sensitive fields, and so on).
  **Staff roles** bundle them; starter roles ship as data: executive, membership, accounting, education, read-only,
  website editor (pages and website settings, no member data; D-0189). An association edits them or adds its own.
- **Field-level rights:** a policy on catalogue fields says, per role or actor (staff, the member themself, a
  broker, an API client, the sync, a website visitor; D-0186), whether a field can be **seen, edited, or edited only by sync**. Forms, the
  member page, the portal, lists, reports, exports and the API all read the same policy. The REALTOR® layer
  registers its M1 access codes as policy entries (D-0084): code 2 editable by the member, code 3 by primary-
  association staff, codes 4 to 8 sync-only. Sensitive fields (9.8) are a field-level rule.
- **Record-level rights:** **scope rules** limit which records a user sees: "people related to my organization and
  its branches" for the broker portal (D-0075), "members of my group" for committee chairs, "my own records" for
  members. A scope is a registered query filter, so lists and reports apply it in the database, not after loading.
- Layers register permissions, field policies and scopes through the extension points (D-0025).

## API clients (9.14)

- **API client tokens:** created by staff with a permission, shown once and stored hashed; **scoped** (read or
  write per resource, or read-only to named published reports, D-0081); an optional expiry date; revocable; each
  client has its own rate limit; every call is logged (client, endpoint, status, time).
- A client token acts as a named API client with its own field policy and scopes (9.13), never as a staff user,
  except published reports, which run with their publisher's permissions (D-0081).
- **OAuth client credentials** (django-oauth-toolkit, already planned for SSO out, D-0079) are added when a partner
  needs them; the scopes are the same.
- Built in #79 (D-0172): tokens `oams_<prefix>_<secret>` kept as a SHA-256 hash, access per API resource, the
  record scopes that list API clients, a calls-per-minute limit, the call log by route; staff screens under
  Settings, "API clients".
- Built in #80 (D-0173): a client can also be given read access to named published reports, which run with their
  publisher's permissions; staff choose them on the client's page.
- Built in #181 (D-0199): the first writes. A client with **write** on the people resource can `POST` and `PATCH`
  people and organizations and `POST`, `PATCH` and `DELETE` their email addresses, phones and addresses (each with
  a `uuid`), through the same edit service as the staff screens, its field policy and its record scopes. A field
  closed to the client answers 403 naming the fields; an invalid value answers 422 with the reasons per field; the
  change history records the client. Organizations can be read at `/api/v1/organizations/`.
- Since #213: a code that names nothing (a contact type, group type, position or membership type) answers 422 with
  the list's active codes in the message ("Valid codes: business, home."); the code lists are staff's to change, so
  the OpenAPI text cannot list them. The History tab names the client that made a change.
- Built in #182 (D-0200): a client with **write** on the memberships resource can `POST /memberships/` (a person's or
  an organization's membership in a starting status, with its first term) and `POST /memberships/{uuid}/terms/`; the
  read level now includes terms (`GET /memberships/{uuid}/terms/`). A failed eligibility check answers 422 with the
  reasons under `eligibility`; sent again with a `note`, the record is added. Status moves are not written through
  the API.
- Built in #183 (D-0201): `POST /people/{uuid}/invitation/` (write on people) sends the portal invitation, and
  `POST /applications/` (write on memberships) starts an application for a person (they are invited or told) or, with
  `submit`, submits it for them. Answers 422 when the person has a login, has no email address or has applied.

## Retention defaults (9.15)

All are settings; these are the defaults:

| Data | Kept |
|---|---|
| Change history (django-pghistory) | forever |
| Message bodies | 2 years; the message record (who, when, subject, status) stays |
| Report runs (D-0081) | the last 20 runs or 90 days, whichever keeps more |
| API call logs and M1 exchange logs | 1 year |
| Login and access logs | 1 year |
| Job records (finished jobs) | 30 days; failures 1 year |
| Website form submissions (D-0190) | set per form; 365 days for a new form |

Pruning runs as a nightly job; what it pruned is logged.

## Who sees communication history (9.16)

Staff with the people view permission see **message records** (subject, when, status, opens if the backend reports
them) on the member page. **Message bodies** need the communications permission. Members see the messages sent to
them in the portal.

## Footprint and the hosted numbers (9.17)

The estimate in [`04-architecture.md`](04-architecture.md) was 0.5 to 1 GB of memory per install before PostgreSQL.
The load test on the skeleton (#31, [`../load-test.md`](../load-test.md), D-0151) measured about 350 MB at rest and
470 MB after the peak hour, plus about 130 MB for PostgreSQL. With the website on and 4,000 website visits an hour
added (#136, D-0195), the whole server peaked at 1.14 GB of the 4 GB. The hosted option's sizing (associations per server)
comes from this measurement, re-run in v0.4 with money in it.

## Open questions

None left open by the owner in this session. Carried:

| Question | Session | Proposed default |
|---|---|---|
| Exact lockout counts, password list source | build | 10 failures in 15 minutes locks for 15 minutes; range API with a local fallback |
| SAQ A wording for the association | before the payments release | check current PCI SSC guidance again |
| When the hosted-option kit is built | when the hosted service goes ahead | not in the first releases |
| CI workflow, release signing and SBOM in the issue list | 10 | part of the skeleton milestone |
