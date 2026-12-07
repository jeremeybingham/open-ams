# Staff UI, member portal, website and reporting

Session 7, 2026-11-27. What each user sees, and how staff get numbers and lists out of the system. Questions are
from [`00-plan-for-the-plan.md`](00-plan-for-the-plan.md) section "Session 7". The owner accepted every proposed
answer as refined during the session, with one change: **custom reports will be a widely used feature, so they get
a well-designed builder of our own** (7.5); the proposal had left custom reports to saved lists, CSV and an outside
tool. After the session the owner added **JSON output and published reports** (repeatable runs fetched or
refreshed by URL, below). Decisions D-0068 to D-0081 in [`../decisions.md`](../decisions.md).

Builds on D-0017 (Wagtail admin as staff shell, htmx), D-0020 (PostgreSQL search), D-0025 (extension points),
D-0026 (custom fields), D-0027 (relationships), D-0031 (logins), D-0036 (staff-confirmed batches), D-0043
(templates), D-0058 (group registration), D-0062 to D-0066 (notifications, list sync, topics).

Read for this session: research areas 8 (portal), 9 (reporting) and 10 (website), Appendix C.

## Where reporting lives

Reporting is a platform piece, **`open_ams.reporting`**, beside `open_ams.notifications` (D-0056): it sits below
every module and knows nothing about them. Each module registers what can be reported on (the catalogue, below);
saved lists, standard reports, the report builder, dashboards and work queues all read from that one catalogue.

## The staff member page (7.1)

Our own view inside the Wagtail admin (D-0017).

```
┌──────────────────────────────────────────────────────────────────────────────┐
│ [photo] Pat Example   Member #10442   ● Active  REALTOR®   ⚠ $120 due  ⚠ COE │
│ pat@example.com · (555) 010-0199 · Example Realty, Main St office            │
├──────────────────────────────────────────────────────────────────────────────┤
│ Overview | Memberships | Money | Requirements | Events | Groups | Comms | History │
├──────────────────────────────────────────────┬───────────────────────────────┤
│ Overview: memberships and terms, balance,    │ Tasks (2 open)                │
│ requirements at risk, next events,           │ Notes (pinned first)          │
│ relationships (offices, companies)           │ Layer panels (e.g. NRDS)      │
└──────────────────────────────────────────────┴───────────────────────────────┘
```

- **Header:** name, photo, member number, status badges and alerts (balance due, requirement at risk, undeliverable
  email, possible duplicate).
- **Tabs:** Overview; Memberships (terms, lifecycle history); Money (ledger balance, invoices, payments, credits);
  Requirements and credentials (status per rule, evidence); Events and transcript; Groups and relationships;
  Communications (message records, D-0062, and topic opt-outs); History (the pghistory trail, D-0021).
- **Notes** (pinned, with author and date) and **tasks**: a light task model with an assignee, a due date and a link
  to any record. A staff member's open tasks show on their dashboard. Not a workflow engine (D-0010).
- Built in #187 (D-0205): notes and tasks as panels on the member and organization pages, a Tasks list, the My tasks
  tile, an overdue-task queue source and the search box (`/admin/work/find/`).
- **Organizations** get the same page, with their people and offices instead of a transcript.
- **Layers add tabs and panels** through the hooks registry (D-0025).
- **One global staff search box** in the admin: name, email, phone, member number, license number, matched with
  PostgreSQL full-text and trigram search (D-0020); layers register more identifiers (NRDS ID).

## Work queues (7.2)

One **"Needs attention"** view with filters by kind, assignee and age.

- Each module registers **queue sources**: a query that returns the records needing a person, with a label and a
  link to the screen that resolves them. Items are computed, not copied; a small table stores only assignment,
  snooze and "done" so that items without a natural end state can be cleared.
- Sources at first: applications to approve (D-0038), failed payments and unmatched deposits (D-0052), bounced or
  undeliverable email addresses (D-0063), requirement problems and pending member-submitted evidence (D-0039,
  D-0040), duplicate pairs (D-0030), import errors (D-0032), failed webhooks and jobs.
- Queue counts show on the dashboard.

Built in #70 (`open_ams.attention`, D-0163): the screen, the state table, the dashboard counts (a dashboard tile
since #81, D-0175) and the first
sources (batches to review, duplicates, import errors, failed message deliveries, failed and stuck jobs); the other
sources come with their modules.

## The catalogue (owner's change, groundwork)

Saved lists, standard reports and the report builder all depend on one **catalogue** of what can be reported on, so
it is built first and built carefully.

- A **source** is a kind of row a report can start from: people, organizations, memberships, membership terms,
  invoices and invoice lines, payments, ledger entries, registrations, attendance, evidence, credentials, group
  memberships, message records, and the layers' own (M1 sync records, licenses).
- Each source declares its **fields** (stable key, label, type, whether it can be filtered, grouped, summed) and its
  **relations** to other sources (a membership's person, a person's preferred address, an invoice's lines). A report
  can follow relations to pull fields from related sources: "memberships, with the person's name and office".
- Fields are **computed fields** where useful (age of an invoice, years of membership, credit hours this cycle),
  defined in Python as ORM expressions, so they work in filters and grouping, not only on screen.
- **Custom fields** (D-0026) appear in the catalogue automatically, typed from their definitions.
- **Permissions per field and per source:** a field can need a permission (money fields need the billing view
  permission, notes and birth dates their own). A user only sees, filters on and exports what they may see.
- Each field is also marked **personal data or not**; this decides where it may appear without a login
  (published reports by secret URL, D-0081) and helps the privacy work in session 9.
- **Field keys are a public interface**, like the API and extension points: saved reports depend on them. Renaming
  or removing one follows a deprecation policy with an automatic rewrite of saved definitions in the migration.
- Every registered field is covered by a generated test that filters, groups and exports it, so the catalogue cannot
  quietly break.

## Saved lists (7.3)

The everyday tool: "who matches these conditions".

- A saved list is a **source plus a structured filter**, stored as versioned JSON, never SQL. Conditions on catalogue
  fields, including related ones, combined with AND, OR and groups ("active members with a balance over $0 OR whose
  COE is due this year").
- **Relative dates:** today, this membership year, last 30 days, the current requirement cycle; so a list stays right
  over time without editing.
- **Dynamic** (re-run each time) or **static** (a snapshot of the rows at a moment, for mailings and audit).
- **Private, shared with roles, or shared with everyone on staff**, in folders.
- The same list drives: screen view with chosen columns, CSV and Excel export, **bulk actions** (add to group, tag,
  send a small message, start a membership batch; changes staff confirm as in D-0036), small sends (D-0065) and the
  Mailchimp / Constant Contact sync (D-0065).

Built in #77 (`open_ams.lists`, D-0170): the filter language in `open_ams.reporting.filters` (shared with the report
builder), the relative dates (modules add theirs with `register_relative_date`), dynamic and static lists, sharing and
folders, the screen with chosen columns, CSV and Excel exports, tags, and the bulk actions add to group, add or remove a
tag and prepare a membership batch (`register_action`). Small sends and the list sync come with D-0065's issues.

## Custom reports: the report builder (7.5, owner's change)

**Owner's change:** the proposal was saved lists plus CSV plus an optional outside tool on a read-only database user,
with no builder of our own. The owner expects custom reports to be one of the most used features, so we build a
report builder and take care to make it good. The outside tool stays as an extra for those who want it (below).

### What a report is

A **report definition**, stored as versioned JSON and checked against the catalogue on save:

| Part | What it holds |
|---|---|
| Source | the row kind it starts from |
| Filter | the saved-list filter language; a report can also start from a saved list |
| Columns | catalogue fields, including fields across relations, with labels and formats |
| Grouping | one or more grouping fields (status, membership type, office, month of a date) |
| Summaries | count, count distinct, sum, average, minimum, maximum per group, with subtotals and a grand total |
| Sort and limit | any column or summary |
| Parameters | values asked when the report runs ("from date", "office", "membership type"), with defaults |
| As of | an optional date: the report shows the state on that date (below) |
| Chart | optional: bar, line or pie over one grouping and one summary |

Two shapes from the same definition: a **list report** (rows and columns, like a saved list with totals) and a
**summary report** (grouped rows with summaries, optionally a cross-tab: rows by one field, columns by another).

### Building one

- A **step-by-step editor** in the staff admin (htmx, no build step): pick a source, add filters, pick columns from a
  searchable field tree that follows relations, group and summarise; a **live preview** of the first rows updates as
  you go.
- **Start from a copy:** every standard report (7.4) is itself a report definition shipped with the code. Staff open
  it, see how it is built, and save a changed copy. This also keeps the builder honest: if a standard report cannot
  be expressed in the builder, the builder is missing something.
- **Drill down:** clicking a number in a summary opens the rows behind it as a list, which can be saved as a list or
  used for a bulk action.

### Point-in-time reporting

Associations ask "how many active members did we have on 31 December last year?" and "what was owed at month end?".
Sources that keep dated history answer that directly: memberships and terms (lifecycle history, D-0036),
relationships (start and end dates, D-0027), group terms (D-0028), credentials, and the ledger (issued records are
never edited, D-0044). A report with an **as-of date** uses the dated rows; fields without dated history are marked
in the field tree as "current value only", so nobody mistakes them for history.

### Running, sharing, scheduling

- **Safe by construction:** definitions compile to Django ORM querysets, never to SQL text from users. Field and
  source permissions apply. Queries run with a statement timeout (a setting).
- **Small reports run at once; big ones run as a background job** (D-0019) and the result is kept for a while with
  the time it was run; the user gets a notice when it is ready.
- **Output:** screen (sortable, paged), CSV, Excel with formatting and totals, PDF for the shaped standard reports
  (rosters, aging) using the D-0043 template system.
- **Sharing** like saved lists: private, roles, all staff; folders; a favourite list on each user's dashboard.
- **Scheduled reports** (research I-11): a report or saved list can be sent on a schedule (daily, weekly, monthly,
  on a date) to staff users as a **link** through `open_ams.notifications`; the download checks the receiver's
  permissions at the time they open it, so no member data travels by email.
- Every run is logged (who, what, when, row count) for the audit trail session 9 sets up.

### JSON output and published reports (owner's addition)

**Owner's addition:** reports have a JSON output, and a report can be **published** as a repeatable process that
outside systems, websites, dashboards and staff fetch by URL, getting fresh content when they call it. The owner
chose the callers (other systems, the website and dashboards, staff in a browser; not anonymous public access), the
refresh behaviour, the access method and push by webhook.

**JSON output** for every report, beside CSV, Excel and PDF:

- A documented, **versioned layout**: report metadata (definition key and version, run ID, run time, as-of date,
  parameters used, row count), columns (field key, label, type), rows keyed by field key, and summaries and totals
  for summary reports.
- Values keep their types: **money and decimals as strings** (D-0021: never float), dates and times in ISO 8601,
  times in UTC with the association's time zone named in the metadata.
- **NDJSON** (one row per line, metadata first) for large results, so callers can stream them.
- The layout is versioned and documented like the API (D-0018) and the message JSON (D-0062); the field keys come
  from the catalogue, so they keep the catalogue's deprecation rules.

**Published reports.** Any report or saved list can be marked published. It then has:

- a stable URL per format: `/api/v1/reports/<key>/latest.json` (also `.ndjson`, `.csv`, `.xlsx`, `.pdf`);
- **runs**: each run is a stored, unchanging snapshot with an ID, time, parameters, row count and its outputs,
  readable at `/api/v1/reports/<key>/runs/<run-id>.json`; older runs are pruned after a count or age set on the report
  (session 9 sets the defaults);
- parameters (the report's run-time questions) passed in the query string; each combination of parameters is its own
  "latest".

**Refresh behaviour (hybrid):**

- `GET .../latest.<format>` returns the latest run **at once**. If it is older than the report's **maximum age**
  (a setting per report), the report is re-run first when it is small enough to finish within a time limit;
  otherwise the stale result is returned with its run time and a background run is started.
- `POST .../run` starts a fresh run in the background and answers `202` with the run's URL; the caller collects the
  result there when its status is "finished".
- Responses carry the run time, an ETag and `Cache-Control`, so callers that poll pay little when nothing changed.
- Runs can also be scheduled (above). Concurrent requests for the same report and parameters share one run; each
  API client has a rate limit.

**Access:**

- Callers use an **API client token** (D-0018; session 9 settles API clients), **scoped read-only to named
  published reports**, sent in a header. Tokens can be revoked; every fetch and run is logged.
- A report runs with the **permissions of the staff user who published it** (their field and source permissions,
  D-0070). If that user loses a permission or leaves, the feed stops and appears in the work queue (D-0069) until
  someone else takes it over.
- A **secret URL** (a long random token in the link, resettable, like the personal calendar feed, D-0067) is allowed
  only for reports whose fields are all marked as containing no personal data; the catalogue marks each field.
- Staff in a browser use their normal login and permissions.
- **Website and dashboards** fetch feeds on the server side (the website module or the outside site's server), never
  with a token in the visitor's browser.

**Push by webhook:**

- A published report can have one or more **webhook targets**. When a run finishes, the target gets a signed POST
  with the run's metadata and a link to collect each output, or the JSON body itself when it is under a size limit.
- Signatures, retries with backoff and idempotency by run ID follow the outgoing hand-off rules (D-0062); failed
  deliveries go to the work queue.

**Later:** "rows changed since the last run" (delta) outputs, and writing runs to storage (an S3 bucket or folder) for
a data warehouse.

Built in #80 (D-0173): layout version 1 (`open_ams.reporting.output`) with JSON and NDJSON exports of reports, runs
and saved lists; publications of a report or saved list (`reports.publish_report`, executive role) at
`/api/v1/reports/<key>/`, with stored runs rendered to every format, the hybrid refresh, one shared run per
parameters, ETags and `Cache-Control`; API clients named on each publication; stopping and taking over; secret URLs
checked on every fetch; signed webhooks with retries; failed deliveries and stopped feeds in "Needs attention";
staff screens under Reports, "Published reports". Not yet: scheduled runs, delta outputs, writing runs to storage.

### Over time

- Definitions are **versioned JSON**; the format has its own version number and migrations, like the API (D-0018).
- On every upgrade a check runs every saved definition against the catalogue and lists any that no longer validate,
  with the reason, before anyone opens them.
- Edits to a definition are kept in history (D-0021), so a changed shared report can be compared and rolled back.

Built in #78 (`open_ams.reports`, D-0171): definitions (version 1) with list and summary shapes, a filter or a
saved list to start from, columns across relations, up to three groupings, summaries with subtotals and a grand total,
sort, limit, parameters and an as-of date; the one-page editor with its field tree and live preview; drill-down (kept
as a static list if wanted); background runs with a "ready" message; screen, CSV, Excel and PDF; sharing, folders,
favourites and copies; the run log and the upgrade check (`check_reports`). Not yet: column formats, cross-tabs,
charts, scheduled reports. Standard reports: below (#81). JSON output and published reports: below (#80).

### What we do not build

No free SQL in the application, no pixel-perfect page designer, no general BI tool (pivot charts of every kind,
joins the catalogue does not declare). Those needs go to the outside tool below.

## Reporting views for outside tools (7.5)

An optional extra for associations with Metabase, Power BI, Excel Power Query and similar.

- A **`reporting` schema** of documented, versioned database views built from the catalogue (one view per source,
  columns named by field key), read through a **read-only database user**.
- The views are a public interface: our table changes do not break them; changes follow the same deprecation rules
  as catalogue fields. Raw tables are not offered for reporting.
- Fields that need a permission are left out of the views, or put in separate views granted to a second database
  role, so the database user cannot see more than a staff role would.

Built in #82 (D-0176): `manage.py reporting_views enable --role ROLE` builds the views for one staff role through the
permission service and grants them to a no-login database role; they are dropped before every `migrate` and rebuilt
after it, nightly and when the role changes. Set-up for the Compose install: `deploy/compose/README.md`.

## Standard reports (7.4)

The Appendix C list, made generic for any association, each a report definition (above):

| Area | Reports |
|---|---|
| Membership | active roster; joins by date range; drops and terminations; members by status, type and office; renewal status |
| Financial | receivables aging; payment history; bill run summary; revenue by product and by account; money collected for other bodies and remitted (D-0049); sales tax (D-0055); deposits and payouts |
| Requirements | status by rule; non-compliant list; credentials expiring; letters of good standing in batch |
| Education | class roster; credits by member (transcript); course revenue; instructor activity |
| Communications | bounces and undeliverable addresses; opt-outs by topic; message history by kind |
| Groups | committee rosters with positions and terms; attendance at group meetings |

The REALTOR® layer adds its own (session 8): COE completion and non-compliance, Fair Housing status, unreported
licensees, RPAC contributions, M1 sync problems.

Built in #81 (D-0174, D-0175): a registry of standard reports (`open_ams.reports.standard`, `register_standard`) written as
read-only reports shared with all staff in a "Standard reports" folder after every `migrate`; staff copy one to
change it. The eleven for v0.2: active roster, joins by date range, drops and terminations, members by status and
type, renewal status, renewals by date range (for the dashboard); requirement status by rule, non-compliant list, credentials expiring, letters in batch; committee
rosters. Not yet: "by office" (offices come with the REALTOR® layer), attendance at group meetings (events, v0.5),
and the financial, education and communications reports (v0.4, v0.5).

## Dashboard (7.6)

The staff home page, with tiles each linked to the report or list behind it:

- members by status and type; joins and drops this period
- renewal progress compared with the same date last year
- money received this month compared with last year; receivables
- requirements at risk
- upcoming events and their registrations
- work queue counts; the user's open tasks; their favourite reports

Tiles come from the same report definitions; layers add tiles through the registry; each staff user can hide,
reorder and add tiles from reports they can see.

Built in #81 (D-0175): a "Dashboard" panel on the admin home page with a tile registry
(`open_ams.reports.dashboard`, `register_tile`). The v0.2 tiles: needs attention, members by status and type, joins,
drops and renewals this year against the same day last year (a new standard report, "Renewals by date range"),
requirements at risk and the user's favourite reports. Each user hides, reorders and adds tiles on "Arrange your
tiles" or with "Add to dashboard" on a report. The "Members by status and type" tile shows only the outer
grouping with its totals ("Active 241"), linked to its rows and to the full report; the renewals tile says it counts
renewal terms recorded, not memberships renewed (#160). Not yet: money, events and own tasks (v0.4, v0.5).

The operating year (#99, D-0177): `OPEN_AMS_OPERATING_YEAR_START` sets the day the association's year starts (the
calendar year by default). Filters offer "this/last operating year" next to "this/last calendar year", each labelled
with the dates it covers; the standard reports that count from the start of the year, and the joins, drops and
renewals tiles, use the operating year ("Joins in 2026–27").

## Member portal (7.7)

Mobile first (D-0010): every screen is designed for a phone, then widened.

- Profile and contact details (with the duplicate and validation rules of D-0027 and D-0030); email preferences by
  topic (D-0066).
- Dues and invoices: view, pay, download PDFs; a saved payment method and autopay, stored at the processor (D-0052).
- Event registrations, tickets and QR codes (D-0060), the transcript and certificates (D-0059).
- Credentials and requirement status, with evidence upload for staff approval (D-0040); letters of good standing
  (D-0043).
- Groups and committees the member belongs to.
- The join application (D-0038) and renewal.
- The personal calendar feed (D-0067).
- Layers add portal pages and panels (registry, D-0025).

## Broker and office portal (7.8)

A **role in the portal**, not a separate application.

- Access comes from a **Relationship role** (D-0027), such as office manager or designated broker, on an
  Organization. The role's code list says which portal rights it grants.
- The role holder sees the people related to that organization (and its branches), their membership status and open
  invoices; pays for several of them in one payment (one bill-to, D-0044); registers a group for an event (D-0058).
- Details and the REALTOR® rules (designated REALTOR®, office of record) in session 8.

## Website (7.9)

**An optional module, `open_ams.website`.** Wagtail itself is always installed because it is the staff shell
(D-0017); the module adds the public site.

- **The portal stands alone** at `/portal/` with its own theme, so an association that keeps its own website links
  to it.
- **Member directory:** a portal page, an embeddable snippet for outside sites, and an endpoint of the API (D-0018).
  Each person can opt out; settings say which fields are shown and to whom (public or members only). Layers add
  searches (the REALTOR® layer's "Find a REALTOR®").
- **With the website module:** Wagtail pages, members-only pages (by membership type or group), event pages fed by
  the events module (D-0057), and simple forms through Wagtail's form builder.
- **First release (v0.3, D-0185):** one site per install, switched on by `OPEN_AMS_WEBSITE` (`/` redirects to
  `/portal/` when off); the directory is off until staff turn it on, then members-only by default. Scope and child
  issues in [`12-roadmap.md`](12-roadmap.md) (10.15).
- **Pages and blocks (D-0186):** home, content, section and news pages with an Atom feed; blocks for rich text,
  images with alt text, calls to action, YouTube and Vimeo videos in our own frame, a public group's people and a
  published report without personal data (shown from its newest run, refreshed in the background). Public pages
  read records as a website **visitor**, an actor of the permission service. Menus are snippets; the footer's
  contact details a setting.
- **Search engines and search (D-0188):** Wagtail's redirects with a file import (old address, new address); a
  sitemap of the pages with no restriction; `robots.txt` from a setting; a canonical address and Open Graph and
  Twitter card tags on every page, with an image for sharing per page (else the theme's logo); page search on
  PostgreSQL full text that shows members-only pages only to those who may see them.
- **Members-only pages (D-0189):** a rule on a page (and those below it) for current members of chosen membership
  types or people serving in chosen groups, standing on a Wagtail "logged-in users" restriction; checked through the
  member's own scopes; a friendly page for those refused, with links to the portal and to applying; never cached for
  others. A "Website editor" starter role edits and publishes pages with no member data.
- **Forms (D-0190):** form pages built with Wagtail's form builder; submissions stored, listed and exported on the
  **Forms** screen by staff holding the submissions permission (not the website editor); staff emailed a link
  (never the content) and an item in "Needs attention" per submission; a honeypot, a minimum fill time and a
  per-address rate limit against spam, no outside service; each form deletes its submissions after its own
  retention period (365 days by default).
- **Media and caching (D-0192):** uploaded files on the volume or in a private S3-compatible bucket, with image
  renditions always at the install's own `/media/images/`; documents linked from pages through Wagtail's view at
  `/documents/`. Public pages shown to visitors without a session are kept in a page cache emptied on every change
  that pages show, and sent with `Cache-Control: public` and a short max-age; everything else says `private`. A CDN
  is documented, not required.
- **Member directory (D-0193):** module `open_ams.directory`, off by default. Listed: people whose current membership
  type gives the "directory" benefit, unless they or staff opted them out. Staff choose the fields from those the
  permission service's `directory` actor may see, and which are public. Members see it in the portal; public fields
  appear on a website page and in an iframe snippet for the sites the setting names; API clients read it at
  `/api/v1/directory/`. Layers add searches with `register_directory_search`.

## Theming (7.10)

- Logo, colours and fonts in settings, applied as CSS custom properties (no build step, D-0017). Colours are checked
  for contrast on save (7.11).
- Full template overrides for associations that want them, through Django's template loading order.
- Built in #128 (D-0187): **Settings → Theme** (logo, favicon, ten colours, text and heading fonts) for the portal and
  the website, served as `/theme/theme.css`; failing colour pairs refused with the ratio; uploaded fonts served from
  the install; `OPEN_AMS_TEMPLATES_DIR` for overrides. How to use it and the templates safe to override:
  [`../theming.md`](../theming.md).

## Accessibility (7.11)

- **WCAG 2.2 AA** for the portal, the website and the staff views we build (Wagtail's own admin also targets AA).
- Automated axe checks in the Playwright tests (D-0022) on every page template; a manual keyboard and screen reader
  check before each release.
- Built in #134 (D-0194) for the website: alt text required on images unless marked decorative; a heading-order
  check that warns on saving a draft and refuses publishing; Wagtail's user bar with its content checker on public
  pages for editors; axe on every page type, the form thank-you page and the user bar.
- The accessibility statement, [`../../ACCESSIBILITY.md`](../../ACCESSIBILITY.md), says what is checked, the
  known limitations and how to report a barrier; keep it in step with these checks.
- **The manual check before a release**, on the demo site (`just demo`, website on), in a browser with the keyboard
  only and then with a screen reader (NVDA on Windows or VoiceOver on macOS):
  - Tab from the top of the home page, a content page, a news post, a form page, the search page, the directory and
    the members-only refusal page: the skip link comes first, every link and control is reached in reading order,
    focus is always visible, and nothing traps it (the video frame lets focus out).
  - Send a form with an error and then without: errors are announced and tied to their fields; the thank-you page
    is announced.
  - With the screen reader: the page title, the landmarks (header, main navigation, main, footer) and the heading
    list read sensibly; images read their alt text and decorative ones are skipped; the current menu item is
    announced as current.
  - Zoom to 200% and to a 320-pixel-wide window: nothing is cut off or needs scrolling sideways.

## Logins (7.12)

**django-allauth** for members and staff.

- Email and password, **login by emailed code or link**, and **passkeys** (WebAuthn).
- **Google and Microsoft sign-in** optional, switched on in settings; an outside login is linked to the existing
  user by verified email, never creates a second person.
- **MFA** (TOTP or passkey) **required for staff**, optional for members. This settles the MFA part left to session 9
  by D-0031; session 9 keeps the rest of security (session lengths, lockout, API clients).

## SSO out (7.13)

The AMS as a login provider for other services (MLS, LMS, a forum).

- **OIDC first**, with django-oauth-toolkit, which also serves the API's OAuth clients if session 9 chooses them.
- **SAML later**, as an adapter, when a partner needs it.
- Planned now, built when a layer needs it. Until then nothing may block it: the user ID shared with other services
  is the Person's UUID (D-0021), and claims (membership status, member number) come from registered providers so
  layers can add theirs.

## What this means for the REALTOR® layer

| REALTOR® need | Core piece |
|---|---|
| NRDS ID in staff search, NRDS panel on the member page | search identifiers and member-page panels (registry) |
| COE, Fair Housing, unreported licensees, RPAC reports | report definitions shipped by the layer, on layer catalogue sources |
| Broker portal for designated REALTORS® and office managers | portal role from a Relationship role |
| Find a REALTOR® | directory search added by the layer |
| Feeds for MLS, lockbox or other vendors that only need a member list | published reports with a scoped token, or the API |
| SSO to MLS and lockbox vendors | OIDC provider (SAML adapter if a vendor needs it) |

## Open questions

None left open by the owner in this session. Carried to later sessions:

| Question | Session | Proposed default |
|---|---|---|
| Designated REALTOR® and office rules in the broker portal; REALTOR® reports and catalogue sources | 8 | in the layer |
| Audit trail of report runs and exports, session lengths, lockout, API clients, who may see communication history | 9 | defaults set in session 9 |
| Default retention of report runs; API client tokens, scopes and rate limits | 9 | defaults set in session 9 |
| Which reports, which builder steps and which portal pages are in the first release | 10 | catalogue, saved lists and the builder with list and summary reports in the first release; cross-tabs, charts and scheduling soon after |
