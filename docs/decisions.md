# Decision log

One entry per decision, newest last. A decision is changed by a new entry that supersedes it ("Supersedes D-00NN");
the old entry stays and gets "Superseded by D-00NN" added to its status. Questions still open live in the session
documents in `plan/`, not here.

Entries are kept as written. Some name the owner's private repositories (the `jeremeybingham/docs` repository,
`mock_one`, `mock1_sync_mvp`, `frankenmock`, `m1-mock`): they are not public, and nothing in this repository needs them.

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
| D-0013 | 2026-11-27 | Repository private until plan and skeleton; keep the name open-ams for now | owner | accepted; name check before going public superseded by D-0180 |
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
| D-0029 | 2026-11-27 | Federation in the core: associations are Organizations; primary/secondary memberships; person or organization holds a membership | owner | accepted; primary/secondary part superseded by D-0035 |
| D-0030 | 2026-11-27 | Duplicates flagged by matching rules, merged by staff; histories kept, UUID redirects | owner | accepted |
| D-0031 | 2026-11-27 | A person has at most one login (email); staff are persons | owner | accepted; MFA settled by D-0078, SSO out by D-0079 |
| D-0032 | 2026-11-27 | One import framework with mapping, test run and report, built early | owner | accepted |
| D-0033 | 2026-11-27 | Editable code lists are data; lists that drive logic are code with data labels | owner | accepted |
| D-0034 | 2026-11-27 | Membership types are data: holder kind, term rule, grace, eligibility checks, requirements, benefit flags, fee link | owner | accepted |
| D-0035 | 2026-11-27 | Core records memberships with any association, any number; primary/secondary and their rules belong to layers | owner | accepted |
| D-0036 | 2026-11-27 | Fixed lifecycle states and allowed moves; every move through one service, logged with reason, can be dated ahead | owner | accepted |
| D-0037 | 2026-11-27 | Calendar or anniversary terms per type, grace period per type, terms as child rows | owner | accepted |
| D-0038 | 2026-11-27 | Online applications: payment with the application, one approval step, optional checklist steps, layer checks | owner | accepted |
| D-0039 | 2026-11-27 | Requirement engine: built-in rule types with settings, fixed or rolling cycles, exemptions, stored status; no rule language | owner | accepted |
| D-0040 | 2026-11-27 | One evidence record with its source; member submissions need staff approval | owner | accepted |
| D-0041 | 2026-11-27 | Reminders automatic; suspensions and terminations prepared as batches that staff confirm | owner | accepted |
| D-0042 | 2026-11-27 | Credentials (licenses, designations, certifications) in the core; outside checks are layer adapters | owner | accepted |
| D-0043 | 2026-11-27 | Letters and certificates from templates, in the portal and in batches, with a public check code | owner | accepted |
| D-0044 | 2026-11-27 | Customer ledger in the AMS, general ledger in the accounting package; issued records never edited, one ledger service | owner | provisional (accountant review) |
| D-0045 | 2026-11-27 | Modules `billing` and `accounting`, gateways in platform `open_ams.payments`; billing above requirements | owner | provisional (accountant review) |
| D-0046 | 2026-11-27 | Posting connector: journal file export first, then a QuickBooks Online connection | owner | provisional (accountant review) |
| D-0047 | 2026-11-27 | Daily summary postings by account; each row posted once; sent postings locked | owner | provisional (accountant review) |
| D-0048 | 2026-11-27 | Staff map products, payment methods, fees and write-offs to accounts | owner | provisional (accountant review) |
| D-0049 | 2026-11-27 | Money collected for other bodies is a liability until remitted; remittances recorded, including processor splits | owner | provisional (accountant review) |
| D-0050 | 2026-11-27 | Deferred revenue as a setting, off by default, using each line's service period | owner | provisional (accountant review) |
| D-0051 | 2026-11-27 | Bill runs draft/review/issue; proration per type (monthly default); late fees staff-confirmed; paid rule and overdue balance | owner | provisional (accountant review) |
| D-0052 | 2026-11-27 | Stripe first behind a gateway interface; hosted fields only; cards, ACH, autopay with consent, plans; deposits and payout reports | owner | provisional (accountant review) |
| D-0053 | 2026-11-27 | Refunds, credits, write-offs and voids by permission through the ledger service | owner | provisional (accountant review) |
| D-0054 | 2026-11-27 | NAR eCommerce adds to Stripe; handled by collected-for-others products and remittances, plus a layer adapter | owner | superseded by D-0089 |
| D-0055 | 2026-11-27 | Sales tax in scope, handled by the core: categories, dated rates, sourcing, exemptions, frozen tax lines, tax report | owner | accepted; details provisional (accountant review) |
| D-0056 | 2026-11-27 | Module order: events above billing; communications is platform `open_ams.notifications` | owner | accepted |
| D-0057 | 2026-11-27 | One Event model with types; courses as catalogue records; multi-session events, attendance per session | owner | accepted |
| D-0058 | 2026-11-27 | Registration: ticket types as billing products, member prices, capacity, waitlist offers, refund policy per event, group registration; guests later | owner | accepted |
| D-0059 | 2026-11-27 | Credits: credit types, staff close the roster, evidence per person and credit type; certificates and transcripts | owner | accepted |
| D-0060 | 2026-11-27 | Check-in by QR token and staff list; virtual events by link and attendance import | owner | accepted |
| D-0061 | 2026-11-27 | Instructors are persons with a role; sponsors are organizations with a level; pay later | owner | accepted |
| D-0062 | 2026-11-27 | Every message is a stored JSON record; delivery backends: direct (anymail/SMTP), provider templates, hand-off to an outside system | owner | accepted |
| D-0063 | 2026-11-27 | Delivery events by verified webhook; bounces and complaints mark addresses undeliverable; domain SPF/DKIM/DMARC check | owner | accepted |
| D-0064 | 2026-11-27 | Staff-editable message templates with registered merge fields, restricted template engine | owner | accepted |
| D-0065 | 2026-11-27 | Bulk email stays in the marketing tool: list sync with unsubscribes back; staff messages up to 500 recipients | owner | accepted |
| D-0066 | 2026-11-27 | One subscription topic model (required or optional) checked by every sender; one-click unsubscribe, postal address | owner | accepted |
| D-0067 | 2026-11-27 | SMS later as a notification backend; iCal feeds (public, personal, per event) | owner | accepted |
| D-0068 | 2026-11-27 | Staff member page with tabs, notes, light tasks and layer panels; one global staff search | owner | accepted |
| D-0069 | 2026-11-27 | One "Needs attention" queue built from queue sources registered by modules | owner | accepted |
| D-0070 | 2026-11-27 | Reporting is platform `open_ams.reporting` with one catalogue of sources, fields and relations; field keys are a public interface | owner | accepted |
| D-0071 | 2026-11-27 | Saved lists: structured versioned JSON filters, dynamic or static, shared; drive exports, bulk actions, sends and list sync | owner | accepted |
| D-0072 | 2026-11-27 | Our own report builder: list and summary reports, parameters, as-of dates, background runs, sharing, scheduled links | owner | accepted |
| D-0073 | 2026-11-27 | Optional `reporting` schema of versioned views for outside tools through a read-only database user | owner | accepted |
| D-0074 | 2026-11-27 | Standard reports (Appendix C, generic) shipped as report definitions; dashboard tiles from reports | owner | accepted |
| D-0075 | 2026-11-27 | Mobile-first member portal; broker/office access as a portal role from a Relationship role | owner | accepted |
| D-0076 | 2026-11-27 | Website is an optional module; portal stands alone at /portal/; directory as page, snippet and API with opt-out | owner | accepted |
| D-0077 | 2026-11-27 | Theming by settings and CSS custom properties, template overrides; WCAG 2.2 AA with axe checks | owner | accepted |
| D-0078 | 2026-11-27 | django-allauth: password, emailed code or link, passkeys, optional Google/Microsoft; MFA required for staff | owner | accepted |
| D-0079 | 2026-11-27 | SSO out: OIDC provider (django-oauth-toolkit) built when a layer needs it; SAML later as an adapter | owner | accepted |
| D-0080 | 2026-11-27 | JSON (and NDJSON) output for every report in a documented, versioned layout; money as strings | owner | accepted |
| D-0081 | 2026-11-27 | Published reports: stable URLs, stored runs, hybrid refresh (max age, POST run), scoped API tokens, publisher's permissions, webhook push | owner | accepted |
| D-0082 | 2026-11-27 | M1 through one adapter: file, mock (from the owner's `frankenmock`) and API implementations; mock stays a separate dev tool | owner | accepted |
| D-0083 | 2026-11-27 | M1 records mapped onto core people, organizations, memberships, credentials and evidence; layer records for the rest | owner | accepted |
| D-0084 | 2026-11-27 | M1 access codes decide who may edit each mapped field | owner | accepted |
| D-0085 | 2026-11-27 | M1 sync: coalesced outbound items with GET-then-PATCH, SUB queue inbound, conflicts to staff, every exchange logged, reconciliation by extract | owner | accepted |
| D-0086 | 2026-11-27 | COE and Fair Housing as course-in-a-cycle rules with NAR dates as settings | owner | accepted |
| D-0087 | 2026-11-27 | State licences: manual entry first, one state's public file as the adapter pattern later | owner | accepted |
| D-0088 | 2026-11-27 | Offices, Designated REALTOR® role, DR certification and unreported-licensee dues lines; LFRO exempt | owner | accepted |
| D-0089 | 2026-11-27 | NAR eCommerce is a payment gateway adapter beside Stripe (hosted checkout only); split at source recorded as remittances; built when access exists. Supersedes D-0054 | owner | provisional (accountant review) |
| D-0090 | 2026-11-27 | MLS and lockbox via published reports, webhooks and SSO; vendor adapters wait for a pilot | owner | accepted |
| D-0091 | 2026-11-27 | RPAC: voluntary donation collected for others, personal funds only, solicitable types only, forwarding schedule, donor records | owner | accepted |
| D-0092 | 2026-11-27 | Find a REALTOR® search and designations in the layer; marks used only as NAR's manual allows, never in the project name | owner | accepted; "only in the layer" and the NAR legal question before going public superseded by D-0182 |
| D-0093 | 2026-11-27 | Ethics complaints and arbitration later; a restricted note and an open-case flag until then | owner | accepted |
| D-0094 | 2026-11-27 | Docker Compose with web, worker, PostgreSQL and Caddy; minimum 2 CPUs, 4 GB, 40 GB disk (to confirm by load test); PostgreSQL 18, then 19 when CloudNativePG supports it | owner | accepted |
| D-0095 | 2026-11-27 | Helm chart in the repo; cloud-managed PostgreSQL or CloudNativePG, both documented; migrations as a pre-upgrade job | owner | accepted |
| D-0096 | 2026-11-27 | Namespace, database and database user per association on shared PostgreSQL servers; one fleet upgrade script; an operations kit, not app code | owner | accepted |
| D-0097 | 2026-11-27 | Nightly encrypted dump off-site (30 daily, 12 monthly) on one server; WAL archiving and PITR on Kubernetes; quarterly restore test | owner | accepted |
| D-0098 | 2026-11-27 | Migrations without downtime; never a manual SQL step; release notes list every migration; minor-to-minor and LTS-to-LTS paths | owner | accepted |
| D-0099 | 2026-11-27 | JSON logs, Prometheus metrics, health and readiness checks, optional Sentry-compatible errors; job failures in the work queue | owner | accepted |
| D-0100 | 2026-11-27 | 12-character passwords checked against breach lists; lockout and rate limits; staff sessions 8 h / 30 min idle, members 2 weeks; CSP and HSTS; CI scanning; SECURITY.md | owner | accepted |
| D-0101 | 2026-11-27 | Sensitive fields marked in the catalogue and readable only with a separate permission; off by default; disk and backup encryption; member JSON export; deletion by anonymising | owner | accepted |
| D-0102 | 2026-11-27 | Hosted pages or frames only; strict CSP with subresource integrity on payment pages and a CSP site-wide for SAQ A; an SAQ A walk-through in the docs | owner | accepted |
| D-0103 | 2026-11-27 | GitHub Actions running `tools/check.sh` on real PostgreSQL; Playwright journeys; invented demo data generator from the first models; signed images on GHCR with SBOM | owner | accepted |
| D-0104 | 2026-11-27 | 5,000 payments and 20,000 portal logins a day on the minimum server; 95% of pages under 500 ms at peak | owner | accepted |
| D-0105 | 2026-11-27 | Not before there are hosted customers; audit trail and documented procedures keep it possible | owner | accepted |
| D-0106 | 2026-11-27 | Action permissions bundled into editable staff roles; field-level policy on catalogue fields (see, edit, sync-only) that carries the M1 access codes; record scopes as registered query filters | owner | accepted |
| D-0107 | 2026-11-27 | Hashed, scoped, expiring, revocable client tokens with per-client rate limits and call logs; OAuth client credentials when a partner needs them | owner | accepted |
| D-0108 | 2026-11-27 | History forever; message bodies 2 years; report runs last 20 or 90 days; API, M1 and login logs 1 year; finished jobs 30 days | owner | accepted |
| D-0109 | 2026-11-27 | Message records visible with the people view permission; bodies need the communications permission; members see their own in the portal | owner | accepted |
| D-0110 | 2026-11-27 | Measured on the skeleton with the load test; hosted sizing follows the measurement | owner | accepted |
| D-0111 | 2026-11-27 | Milestones in order: v0.1 skeleton, v0.2 memberships and reporting, v0.3 money (after the accountant), v0.4 events and communications, v0.5 REALTOR® layer, v1.0 | owner | accepted; order superseded in part by D-0178 |
| D-0112 | 2026-11-27 | One GitHub milestone and tracker issue per release; v0.1 child issues now, later ones when each milestone starts | owner | accepted |
| D-0113 | 2026-11-27 | Definition of done for a feature | owner | accepted |
| D-0114 | 2026-11-27 | Look for a pilot association when v0.3 (money) starts | owner | accepted |
| D-0115 | 2026-11-27 | Repository public at v0.1, once the trademark search and NAR legal's answer are in | owner | accepted; superseded by D-0180 |
| D-0116 | 2026-11-27 | SPDX `AGPL-3.0-or-later` header on every file, checked by `reuse lint`; layers in this repo AGPL | owner | accepted |
| D-0117 | 2026-11-27 | DCO sign-off checked by a GitHub Actions job on pull requests | owner | accepted |
| D-0118 | 2026-11-27 | The upgraded M1 mock lives in its own private repo `m1-mock`, MIT, without NAR's guide | owner | accepted |
| D-0119 | 2026-11-27 | Layer order: mock and file adapter, mapping and import, COE/Fair Housing, offices and DR, dues products, RPAC and Find a REALTOR®; eCommerce and API adapter when access exists | owner | accepted |
| D-0120 | 2026-11-27 | Staff-shell prototype early in v0.1, right after the people models; it decides Wagtail admin or our own staff UI | owner | accepted |
| D-0121 | 2026-11-27 | v0.2 reporting: catalogue, saved lists, builder with list and summary reports, JSON, published reports; cross-tabs, charts and scheduling after v1.0 | owner | accepted |
| D-0122 | 2026-11-27 | A "Later" list of features built only when a pilot or a layer asks | owner | accepted |
| D-0123 | 2026-11-27 | 0.x releases until v1.0; v1.0 on Django 6.2 LTS | owner | accepted |
| D-0124 | 2026-11-27 | Licence data in REUSE.toml: docs and config AGPL, copyright "The open-ams contributors"; source material under a LicenseRef that grants nothing | Claude (#11) | accepted (owner); source-material part superseded by D-0127 |
| D-0125 | 2026-11-27 | Both packages ship in one distribution (`open-ams`) until a layer needs its own release; settings from environment variables only | Claude (#11) | accepted (owner) |
| D-0126 | 2026-11-27 | CI tools: Dependabot (not Renovate), gitleaks, pip-audit on `uv.lock`, all in CI only; Dependabot PRs exempt from the DCO check; merge commits not checked | Claude (#12) | accepted (owner) |
| D-0127 | 2026-11-27 | Source material (M1 schema files, research PDF) moved out of the repo to the private docs repo; git history cleaned at the going-public check | owner | accepted; history clean-up superseded by D-0181 |
| D-0128 | 2026-11-27 | Job wrapper details: `manage.py worker`, schedules in `OPEN_AMS_TIME_ZONE`, missed runs skipped, pruning at 02:30, cancelled and aborted jobs count as finished, stuck = dead worker 5 min or due 1 hour | Claude (#13) | accepted (owner) |
| D-0129 | 2026-11-27 | The four CI checks are required to merge into `main` (branch protection); no required reviews; admins can bypass | owner | accepted |
| D-0130 | 2026-11-27 | Change history details: `open_ams.history` wraps pghistory; staff accounts tracked through proxy models; Wagtail core installed now for its audit log; login and access records kept 1 year; history not append-only | Claude (#14) | accepted (owner) |
| D-0131 | 2026-11-27 | Catalogue base: a registry in code (no tables) filled from each app's `catalogue.py`; fields personal unless declared otherwise; renamed keys kept as former keys; computed fields take the relation prefix; registrations checked by a system check and a generated test per field | Claude (#15) | accepted (owner) |
| D-0132 | 2026-11-27 | Permission service details: roles are Django groups with a `Role` row for scopes; starter roles installed by `migrate`, each grant added once; field rules and scopes in code from each app's `access.py`; unruled fields staff and sync only; sensitive fields off until a switch is registered; roles union their scopes, an unknown scope allows nothing | Claude (#16) | accepted (owner) |
| D-0133 | 2026-11-27 | People module details: platform app `open_ams.core` for code lists, custom fields and the sensitive-field switch; persons, organizations, relationships and contact points as planned | Claude (#17) | accepted (owner) |
| D-0134 | 2026-11-27 | Groups and federation details: groups with type, parent, dates and visibility; terms as rows with no overlapping terms for the same position; an association's parent must be an association | Claude (#18) | accepted (owner) |
| D-0135 | 2026-11-27 | Duplicates and merge details: people only; name, email and phone rules; pairs staff merge or dismiss; survivor keeps its values unless staff take others, blanks filled; every pointing row moves; two logins or clashing terms refuse the merge; merged person deleted, its UUID redirects in one step, its history read with the survivor's | Claude (#19) | accepted (owner) |
| D-0136 | 2026-11-27 | Import framework built on our own (stdlib `csv`, openpyxl), not django-import-export; platform app `open_ams.imports` with importers registered by modules and layers; file rows kept per run, mapping checked through the permission service, test run rolled back, import as a job in chunks with per-row savepoints and resumable; people importer matches on UUID, member number, email or a text custom field, never clears values, adds contact points, flags duplicates; rows pruned after 90 days | Claude (#20) | accepted (owner) |
| D-0137 | 2026-11-27 | Demo data generator: platform app `open_ams.demo`, `manage.py demo_data` into an empty database only; a `demo.py` step per module or layer; invented values from built-in lists (no Faker), RFC 2606 email domains, fictional 555-01xx phones; same seed, same data; `demo-staff` user; example people import file; a test that every model has demo rows | Claude (#21) | accepted (owner) |
| D-0138 | 2026-11-27 | Staff shell: Wagtail admin carries the staff back office (prototype measured on 10,000 demo members); our screens are Django views inside it; member page panels registered by modules; htmx beside Wagtail's Stimulus | Claude (#22) | accepted (owner) |
| D-0139 | 2026-11-27 | Minimal notifications: `open_ams.notifications` sits just above people; message kinds registered per module with merge fields and a topic key; render on send, claim-then-send for once-only delivery, failures recorded by error kind and not retried by themselves; secret kinds keep no merge data or body; email settings fill Django 6.1 `MAILERS` (Django 6.1 minimum), anymail for providers | Claude (#23) | accepted (owner) |
| D-0140 | 2026-11-27 | The custom user model of D-0031 built now: `accounts.User` in a new app `open_ams.accounts`, email as the login name (unique, case-insensitive), no username; accounts and their role links tracked there; history migrations regenerated (nothing released) | Claude (#24) | accepted (owner) |
| D-0141 | 2026-11-27 | Login details: django-allauth with password, emailed code and passkeys; no emailed link (allauth has none); signup closed; addresses confirmed by code; staff must add TOTP or a passkey; lockout of 5 failures per 15 min per account through allauth rate limits on a database cache; breach check against Have I Been Pwned (k-anonymity) falling back to the common-password list; staff sessions 8 h with 30 min idle, member sessions 14 days; Wagtail login sends to allauth | Claude (#24) | accepted (owner) |
| D-0142 | 2026-11-27 | Portal shell details: app `open_ams.portal` (layer above groups and accounts), page registry `register_page`, allauth pages restyled by a layout override, members land on `/portal/`; profile shown and edited only through the field policy; adding or removing a contact point needs edit access to its required fields; a new preferred row takes over; a login with no person sees a notice; theming by CSS custom properties for now; demo member login; axe checks in Playwright (dev deps, `browser` marker, Chromium installed in CI) | Claude (#25) | accepted (owner) |
| D-0143 | 2026-11-27 | Security headers: Django's CSP on every page with no inline code (one hashed allauth style); the Wagtail admin allows inline scripts and styles; views may set their own policy (payment pages); HSTS one year by default outside DEBUG, subdomains and preload off; forwarded-proto and HTTPS redirect opt-in; same-origin framing and referrer; no Gravatar or Wagtail update check; SECURITY.md (7-day acknowledgement, 90-day disclosure, latest release supported) | Claude (#26) | accepted (owner) |
| D-0144 | 2026-11-27 | Monitoring details: package `open_ams.observability` (bottom layer); JSON logs on standard error (not standard output, so command output stays clean), exceptions by type and frames only, routes instead of paths, job arguments cut; `X-Request-ID` kept from the proxy when well-formed; `/healthz`, `/readyz` answered before the host check and HTTPS redirect; `/metrics` off until `OPEN_AMS_METRICS_TOKEN` is set (bearer token), request counters by route plus database gauges (jobs, stuck jobs, waiting and failed messages), multiprocess through `PROMETHEUS_MULTIPROC_DIR`; Sentry (`sentry-sdk`) by `OPEN_AMS_SENTRY_DSN` with an allow-list scrubber, no tracing | Claude (#27) | accepted (owner) |
| D-0145 | 2026-11-27 | Container image and Compose details: two-stage uv build on python:3.14-slim, uid 10001, no system packages, WeasyPrint deferred until PDFs; WhiteNoise with hashed names when collected; only image renditions served from the media volume; `open_ams.gunicorn_conf`; a `migrate` service before web and worker; read-only containers; `db` in a profile; smoke test in CI (not required) | Claude (#28) | accepted (owner) |
| D-0146 | 2026-11-27 | Backup details: a `backup` Compose service with its own small image (postgres:18 + age + rclone), one script for backup and restore; one age-encrypted tar per night (dump, row counts in the dump's snapshot, media) to any rclone remote; monthly = first of the month; restore by test (scratch database) or live (app stopped, `--yes`), key piped in; runs recorded in `backups_backuprun`; morning check and gauges behind `OPEN_AMS_BACKUP_CHECK`; test restore due each 92 days; records kept a year | Claude (#29) | accepted (owner) |
| D-0147 | 2026-11-27 | Release build details: `release.yml` on `v*` tags and by hand; app and backup images on GHCR (X.Y.Z, X.Y, latest; trials `test-<commit>`); Trivy scan fails on fixable HIGH/CRITICAL and makes the SPDX SBOM; cosign keyless with the SBOM as a signed attestation once public, a per-run key and no public log while private; tags refused while private; base image's pip and gosu removed, Debian security updates applied at build; Compose pulls the backup image | Claude (#30) | accepted (owner) |
| D-0148 | 2026-11-27 | Client addresses behind a proxy: `OPEN_AMS_TRUSTED_PROXY_COUNT` (allauth's `ALLAUTH_TRUSTED_PROXY_COUNT`, default 0) takes the client from `X-Forwarded-For`; Compose sets 1 for Caddy; login records use the same address as the rate limits | Claude (#31) | accepted (owner) |
| D-0149 | 2026-11-27 | Load test method: `tools/load-test.sh` runs the Compose install in a Docker-in-Docker box limited to the minimum server (2 CPUs, 4 GB, no swap) with Locust outside it; peak hour 4,000 portal visits (login, home, profile, one in five saves details, logout) plus 10 staff users (list, search, member page every 5 to 15 s); 10,000 demo members; footprint sampled at rest and under load | Claude (#31) | accepted (owner) |
| D-0150 | 2026-11-27 | Password hashes: Argon2id (`django[argon2]`, Django's settings: 100 MB, two passes) first in `PASSWORD_HASHERS`, PBKDF2 kept to check older hashes, which are rehashed at the next login | Claude (#31) | accepted (owner) |
| D-0151 | 2026-11-27 | Minimum server stays 2 CPUs, 4 GB, 40 GB: the load test (D-0149, with Argon2, D-0150) met the D-0104 target with 95% of requests under 300 ms, at most 884 MB of memory and 1.1 CPUs; per install before PostgreSQL about 350 MB at rest; results in `docs/load-test.md` | Claude (#31) | accepted (owner) |
| D-0152 | 2026-11-27 | Catalogue fields marked `dated` hold a row's own in-force dates (memberships, terms, relationships, group memberships); as-of reports filter on them; every other field is its current value | Claude (#68) | accepted (owner) |
| D-0153 | 2026-11-27 | Membership types: eligibility checks are child rows (a registered check key plus generic settings: number, other type, code) edited inline on the type; benefits are registered flag keys; a layer's types are created by `migrate` when their code is missing and never changed after; requirements (#74) point at types, the type stores no link | Claude (#68) | accepted (owner) |
| D-0154 | 2026-11-27 | Memberships: the association defaults to `OPEN_AMS_ASSOCIATION`; a status field with D-0036's states now, moves in #69; types and holders in use cannot be deleted; "holds another type" counts active or provisional, not ended, with any association | Claude (#68) | accepted (owner) |
| D-0155 | 2026-11-27 | Term dates: anniversary terms run the length from the start; calendar terms end before the next renewal date (renewal day 1 to 28, then every term length), so a first term is short; terms of one membership never overlap; renewal due is the grace period after the latest term | Claude (#68) | accepted (owner) |
| D-0156 | 2026-11-27 | Type screens under Settings in the Wagtail admin, checked through the permission service (`ServicePermissionPolicy`); the membership role adds and changes types, only the executive role deletes them | Claude (#68) | accepted (owner) |
| D-0157 | 2026-11-27 | Membership moves table: applied → rejected, withdrawn, provisional, active; rejected and withdrawn → applied; provisional → active, suspended, withdrawn, lapsed, terminated, resigned, deceased; active ↔ suspended, and both → lapsed, terminated, resigned, deceased; lapsed, terminated, resigned → active (reinstatement) or deceased; deceased is final. A move to an ending state sets `ended_on` to its effective date, a move back clears it | Claude (#69) | accepted (owner) |
| D-0158 | 2026-11-27 | A suspension or termination needs a person: one staff member's own move, or a confirmed membership batch; jobs, imports and layers prepare a batch. Confirming runs the moves at once in the request; a move no longer allowed is recorded on its item, not raised | Claude (#69) | accepted (owner) |
| D-0159 | 2026-11-27 | Scheduled moves: a daily job at 00:05 association time applies moves whose day has come, re-checking each; a move no longer allowed is cancelled with the reason as its note | Claude (#69) | accepted (owner) |
| D-0160 | 2026-11-27 | Grace job: renewal due stays computed (not stored); the same daily job moves an active or provisional membership to lapsed, effective the day after grace ends, unless it already has a scheduled move | Claude (#69) | accepted (owner) |
| D-0161 | 2026-11-27 | Status labels are ten fixed rows staff rename (reports show the built-in labels); reasons are a code list; `status_changed` is sent inside the applying transaction; layers map their codes onto core states through `register_status_codes` (one code per state per system, one code may cover several states) | Claude (#69) | accepted (owner) |
| D-0162 | 2026-11-27 | Lifecycle screens in the Wagtail admin: a status page per membership and batch screens; the executive and membership roles move memberships and confirm batches; accounting, education and read-only roles see status changes and batches | Claude (#69) | accepted (owner) |
| D-0163 | 2026-11-27 | Work queue: a platform app `open_ams.attention` below the domain modules; sources register in each app's `attention.py` and are shown to staff holding the source's permission, read through `scoped`; at most 500 items per source; titles carry no personal data; `ItemState` stores assignment, snooze and done by kind and key; failed and stuck jobs need `attention.view_job_problems` (executive); items without a screen yet have no link | Claude (#70) | accepted (owner) |
| D-0164 | 2026-11-27 | Applications: a type opts in (`applications_open`) with its questions and checklist steps; the application makes the membership in `applied`; checks (the type's eligibility checks and layer `register_application_check`) run on submission and before approval and never reject; approval sets the join date to that day, moves to provisional while steps are open (else active) and grants the first term; the last step done makes it active; persons only, and only members with a login (signup stays closed); answers are shown to staff who may view applications; new permission `memberships.decide_application` | Claude (#71) | accepted (owner) |
| D-0165 | 2026-11-27 | Credentials live in a new core module `open_ams.requirements` (above memberships), which registers the "holds a credential type" eligibility check (by type code); "expired" is worked out from the expiry date, never stored; the issuer is an organization or a name, not both; outside checks are adapters a layer registers (`register_adapter`), run by staff from the credential screen, updating status and dates only when the issuer has the credential and always recording the check; credentials are not unique, so a merge moves them | Claude (#72) | accepted (owner) |
| D-0166 | 2026-11-28 | Evidence lives in `open_ams.requirements`: one record with person, kind, hours, completion date, source, status (pending, approved, rejected), who entered it, an optional file and a generic link to what made it; staff, import and outside-sync entries are approved at once, a member's portal submission needs a file and counts only once staff approve it; PDF, JPEG and PNG up to `OPEN_AMS_EVIDENCE_MAX_MB` (10), checked by content, stored under a random name and served only by permission-checked views; new permission `decide_evidence`; the import run reaches the importer through `current_run()` | Claude (#73) | accepted (owner) |
| D-0167 | 2026-11-28 | The requirement engine: four core rule types registered through `register_rule_type` (credit hours, a named course, a valid credential, a document on file); rules apply to holders of their membership types with this association in active, provisional or suspended memberships; a stored status per person, rule and cycle (met beats exempt, late evidence clears an overdue cycle); recalculated in the same transaction for a person's changes, by a job for a rule change and nightly at 00:30; due and overdue rows go when a rule stops applying, met and exempt rows stay; type exemptions on the rule, person exemptions with dates and who granted them; overdue requirements in "Needs attention" | Claude (#74) | accepted (owner) |
| D-0168 | 2026-11-28 | Requirement consequences: reminder days per rule (default 90/60/30 before, 1 and 30 after) and per credential type (90/60/30 before, none after), sent nightly through notifications and recorded once each; suspend and terminate days after the deadline on the rule; on each day a job prepares a membership batch for staff to confirm; people who meet the requirement leave a waiting batch; reinstatement suggested in "Needs attention" once nothing is overdue | Claude (#75) | accepted (owner) |
| D-0169 | 2026-11-28 | Letters and certificates: a core module `open_ams.documents` above requirements with registries of document kinds and good-standing checks (billing and layers add theirs); three core kinds; the PDF is stored as issued and the same document on the same day is given back; withdrawal instead of edits; 12-character check codes and a public check page at `/check/` with only name, kind, date and validity, not indexed; staff batches by membership type, run by a job within the requester's scope, with one combined PDF; `OPEN_AMS_PAPER_SIZE` (letter); no fetched resources in the templates | Claude (#76) | accepted (owner) |
| D-0170 | 2026-11-28 | Saved lists: the filter language `open_ams.reporting.filters` shared with the report builder (versioned JSON, all/any groups, one related row per group, relative dates registered by modules); module `open_ams.lists` at the top of the layers; lists run with the reader's permissions and are refused when they filter on a field the reader cannot see; static lists keep row keys and show today's values; only the owner changes a list; global folders; tags in the lists module; bulk actions behind a review-and-confirm step, the membership action only prepares a batch; exports recorded as access records | Claude (#77) | accepted (owner) |
| D-0171 | 2026-11-28 | Report builder: module `open_ams.reports` at the top of the layers (reuses the lists' folders); definition version 1 (source, shape list or summary, saved list or filter with parameters, columns, up to 3 groupings by value, day, month or year, summaries, subtotals and a grand total, sort, limit, as-of date); one relation to several rows per summary; runs with the reader's permissions (columns they may not see left out, anything else refused); totals cover every row found; inline up to settings, else a background job with a kept gzip result and a "ready" message; exports re-run or read the kept result and are access records; drill-down can keep its rows as a static list; upgrade check on `migrate` and `check_reports` | Claude (#78) | accepted (owner) |
| D-0172 | 2026-11-28 | First API (`/api/v1/`) on Django Ninja (prototype: simpler than DRF); module `open_ams.api` at the top of the layers; API client tokens `oams_<prefix>_<secret>` stored as prefix + SHA-256 hash, shown once; access per registered API resource (read only so far); field rules opt API clients in field by field, sensitive fields never; record scopes limit only their own sources (as for roles), new scopes `current_members` and `current_memberships`; rate limit by counting the last minute's calls (429); every call logged by route, kept a year; no docs page (CSP); 301 for a merged person; published reports left to #80 | Claude (#79) | accepted (owner) |
| D-0173 | 2026-11-28 | JSON output layout v1 (`open-ams.report`, rows keyed by field key) for reports and saved lists; published reports in `open_ams.reports` with API routes in `open_ams.api` at `/api/v1/reports/`; executive-only `publish_report`; inline run when small, else stale result or 202; one shared run per parameters (advisory lock); feed stops on publisher problems until taken over; secret URLs only with no personal field, checked on each fetch; https webhooks signed with HMAC-SHA256, 5 retries, failures in the work queue; prune keeps the last N runs or N days, whichever keeps more | Claude (#80) | accepted (owner) |
| D-0174 | 2026-11-28 | Standard reports: a registry in `open_ams.reports.standard` (`register_standard(StandardReport(...))`, the core's ten in that file, a layer's from its `AppConfig.ready`); written after every `migrate` as ordinary `Report` rows with `standard_key`, shared with all staff, owner none, in a "Standard reports" folder, and kept equal to the code; nobody changes or deletes them (superusers neither), staff copy one to see and change it; a standard report whose registration is gone stays and the upgrade check marks it; "members by office" waits for offices (REALTOR® layer) | Claude (#81) | accepted (owner) |
| D-0175 | 2026-11-28 | Staff dashboard: a panel on the Wagtail admin home page; tile registry in `open_ams.reports.dashboard` (`register_tile(Tile(...))`): report tiles show a standard report's count (optionally against the same day last year, with every relative date moved back a year) or a summary's first 12 rows with drill-down, own tiles give a template and context; core tiles: needs attention, members by status and type, joins, drops and renewals this year against last year, requirements at risk, favourite reports; one layout row per user (order, hidden, added reports); tiles run with the reader's permissions, are left out when the reader cannot see their rows, and give up after 3 seconds; new standard report "renewals by date range" and catalogue field `membership_terms.created_at` | Claude (#81) | accepted (owner), operating year to follow in v0.2 (#99) |
| D-0176 | 2026-11-28 | Reporting views for outside tools: `manage.py reporting_views enable --role ROLE` makes a `reporting` (or `reporting_*`) schema with one view per catalogue source, built for one staff role through the permission service (its fields, sensitive switches and record scopes; a scope that needs a signed-in user is refused) and granted to a no-login database role (`open_ams_<schema>`) that has no right on any table; columns `_id`, the field keys, each former key as a copy, `_<relation>_id` for links to one row; `_about` and `_columns` describe them; one row per schema in `reports.ReportingSchema`; views dropped before every `migrate` and rebuilt after it, nightly and soon after the role changes; dropped at once when the role is deleted; custom fields and links to several rows left out | Claude (#82) | accepted (owner) |
| D-0177 | 2026-11-28 | Operating (fiscal) year: deploy setting `OPEN_AMS_OPERATING_YEAR_START` (`MM-DD`, default `01-01`, the calendar year; 02-29 falls on 28 February in other years) read by `open_ams.years`; years named by the calendar year they start in (`2026` or `2026–27`) and shown with their dates; new relative dates `this_operating_year` and `last_operating_year` next to the unchanged calendar ones; standard reports' "from" defaults and the dashboard's joins, drops and renewals tiles follow the operating year; membership terms and requirement cycles get no new option (calendar terms already renew on a set day, fixed cycles already start on a set date); money (v0.3) uses the same setting | Claude (#99) | accepted (owner) |
| D-0178 | 2026-11-28 | Website and directory is its own milestone, v0.3, next after v0.2; money becomes v0.4, events and communications v0.5, the REALTOR® layer v0.6; scope settled in #105 | owner (renumbering: Claude) | accepted (owner); renumbering accepted (owner) |
| D-0179 | 2026-11-28 | A mail catcher (Mailpit) for demo and test installs, relaying chosen addresses to real SMTP | Claude (#104), owner request | accepted (owner) |
| D-0180 | 2026-11-28 | Repository goes public now, before the v0.1.0 tag (#114); no trademark search first (the name can change later if needed); the NAR legal question no longer gates going public | owner | accepted |
| D-0181 | 2026-11-28 | No history rewrite at going public: the source material stays in git history, issues and PRs stay as written | owner | accepted |
| D-0182 | 2026-11-28 | REALTOR® used wherever needed: in prose always capitals with ®; code and interface labels may leave the ® out; other mark questions wait for the REALTOR® layer work | owner | accepted |
| D-0183 | 2026-11-29 | Mission (a free alternative to the systems associations are locked into) and six principles: staff first; use what works; customize as needed; reduce complexity; remember what works and repeat it; above all, interoperability, open to development and instrumented from the start | owner | accepted |
| D-0184 | 2026-11-29 | A new Integrations milestone: an integration framework, outgoing event webhooks, full API coverage and a full data export, then optional pre-built integrations that staff can change (QuickBooks Online, Mailchimp, Constant Contact first); after v0.5, before the REALTOR® layer | owner (contents and place: Claude) | accepted (owner) |
| D-0185 | 2026-11-29 | v0.3 website first-release scope (#105): one site per install; module always installed, switched on by `OPEN_AMS_WEBSITE`, `/` redirects to `/portal/` when off; standard page types and blocks with a published-report block; forms stored, emailed and queued, honeypot and rate limit, no captcha; directory off, members-only when on; no page importer, redirects with CSV import; cache headers and a page cache, S3 storage by setting; 11 child issues #126-#136 | owner (defaults for theming, editor guards and search: Claude) | accepted; Claude's defaults accepted (owner) |
| D-0186 | 2026-11-29 | Website pages and blocks (#127): a `visitor` actor in the permission service for public pages (names and positions of current terms in public groups only); the people block reads through it; the report block shows only publications without personal fields, never runs while a page waits and caches the rendered rows; video only from YouTube and Vimeo by oEmbed, in our own frame, with frame-src widened on those pages only; menus as one snippet per place, footer contact as a setting | Claude (#127) | accepted (owner) |
| D-0187 | 2026-11-29 | Theme (#128): one generic setting `portal.ThemeSettings` (logo, favicon, ten colours, text and heading fonts) in `open_ams.portal`, so the portal keeps it with the website off; served as `/theme/theme.css` (custom properties, versioned address, cached a year) after each stylesheet; fonts are five system stacks or an uploaded WOFF2/WOFF (2 MB, checked by its first bytes) served from `/theme/fonts/`; fourteen colour pairs checked for WCAG 2.2 AA on save (4.5:1 text, 3:1 focus outline), ratio rounded down; logo alt text empty beside the site name; executive role edits it; `OPEN_AMS_TEMPLATES_DIR` for overrides, safe templates listed in `docs/theming.md` | Claude (#128) | accepted (owner) |
| D-0188 | 2026-11-29 | Search engines and search (#129): Wagtail's redirects and their CSV/TSV/XLSX import (new address in full), answering only while the website is on; sitemap of live pages with no restriction; `robots.txt` from a setting, sitemap line added; canonical address, Open Graph and Twitter card tags, an image for sharing per page, else a news post's image, else the theme's logo; absolute addresses from `OPEN_AMS_BASE_URL`, else the request; `/search/` on PostgreSQL full text over `visible_pages(request)`, not indexed; executive role edits redirects and robots.txt | Claude (#129) | accepted (owner) |
| D-0189 | 2026-11-29 | Members-only pages and the website editor (#130): a rule `website.MembersOnly` on a page (and those below) standing on a Wagtail "logged-in users" restriction of its own, so sign-in redirect, sitemap, page listings and caching follow Wagtail; admitted through the member's own scopes: a current (active or provisional) membership with this association of a chosen type, or a term today in a chosen group, or any current membership when none is chosen; every rule above a page must admit; no staff bypass (preview instead); a 403 friendly page naming types and the groups the member may see, with portal and apply links; restricted pages answered `Cache-Control: private`; starter role "Website editor" with page, image and document rights on the root (installed once, like grants) and the website settings, no member data; executive gets the same page rights | Claude (#130) | accepted (owner, with a caveat) |
| D-0190 | 2026-11-29 | Website forms (#131): Wagtail's form builder and its `FormSubmission` table; staff emailed through `website.form_submitted` (form title and a link, never the content) at the form's addresses; each submission a "Needs attention" item until done; reading and exporting submissions needs `website.view_form_submissions` (executive) on top of page rights, so the website editor builds forms without reading them; spam: honeypot and signed fill time answered as success, per-address rate limit (10 an hour, hashed address in the cache) answered 429, counted in `open_ams_website_form_spam_total`; retention per form, default 365 days; not in the reporting catalogue | Claude (#131) | accepted (owner) |
| D-0191 | 2026-11-29 | The website switch read per request; page screens hidden, not locked; no Sites screen; one route label | Claude (#126) | accepted (owner) |
| D-0192 | 2026-11-29 | Media and caching (#132): uploaded files on the volume or, with `OPEN_AMS_S3_BUCKET`, a private S3-compatible bucket (django-storages); file addresses stay on the install, renditions answered by Caddy from the volume or by the app; documents at `/documents/` through Wagtail's view; a page cache in its own database table for anonymous public pages (no query string, no restriction, no cookie set), emptied on any change pages show, 600 s; `Cache-Control: public, max-age=60` and `Vary: Cookie` on those, `private` on the rest; CDN documented; with a bucket, backups cover the database and the bucket's own versioning covers the files | Claude (#132) | accepted (owner) |
| D-0193 | 2026-11-29 | Member directory (#133): new module `open_ams.directory`; a `directory` actor in the permission service whose scopes list people with a current membership with this association of a type giving the "directory" benefit and no opt-out, with their preferred email, phone and address and current organization; one setting (off by default) with the fields shown, chosen from those the field policy offers the actor, and the public ones among them (none: members-only); members with a current membership see it in the portal; public fields on a website directory page and an iframe snippet at `/directory/embed/` whose `frame-ancestors` come from the setting; an API resource `directory` reading as the directory, not the client's scopes; opt-out by the member on the profile and by staff on the member page, a staff opt-out the member cannot undo; layer searches by `register_directory_search`; directory answers never cached | Claude (#133) | accepted (owner) |
| D-0194 | 2026-11-29 | Website accessibility guards (#134): alt text required on image blocks and news images unless marked decorative (empty `alt`); a heading-order check over what editors add below the title (rich text headings and block headings as level 2; no skipped level, none empty) that warns on saving a draft and refuses the editor's Publish, read from the blocks, not the rendered page; Wagtail's user bar with its content checker on public pages for editors; axe on every website page type, the form thank-you page and the user bar; a manual keyboard and screen reader check before each release, listed in the plan; `ACCESSIBILITY.md` (AA as a target, not a claim; barriers as `accessibility` issues, acknowledged within 7 days) | Claude (#134) | accepted (owner) |
| D-0195 | 2026-11-30 | Load test with public pages (#136): 4,000 signed-out website visits an hour next to D-0149's portal and staff mix (home plus three pages with images, one page view in four with a query string so it is built, one visit in five a site search, one in five a directory search, one in twenty the contact form); members also open the members-only page and the portal directory; users paced from their own random start, not Locust's `constant_pacing`; the test waits for the demo's background jobs and names the demo association; result: 95% of all requests under 200 ms, every page under 500 ms, at most 1.14 GB, so the minimum server (D-0151) holds | Claude (#136) | accepted (owner) |
| D-0197 | 2026-12-05 | No Dependabot update PRs; dependencies bumped by hand, pip-audit stays in CI | Owner | accepted (owner) |
| D-0198 | 2026-12-06 | Staff essentials (v0.3.2) before money: add and edit people, organizations, memberships and terms, a membership importer, portal invitations, applications online by default or started by staff, import, merge and group screens, notes, tasks and one search box; API writes for people, organizations, memberships and group memberships pulled forward from v0.6; the definition of done asks that staff can do it from a screen and API clients through the API | Owner (Claude's assessment) | accepted (owner) |
| D-0199 | 2026-12-06 | People and organizations edited by staff, portal and API (#181): one edit service `open_ams.people.edit`; duplicates flagged on add, never refused; one preferred contact point per kind; contact points get UUIDs; a write level on the people resource (people, organizations, contact points); Organizations in the sidebar | Claude (#181) | accepted (owner) |
| D-0200 | 2026-12-06 | Memberships and terms by hand (#182): edit service `open_ams.memberships.edit`; a new membership starts applied, provisional or active; eligibility failures are warnings passed with a note kept on the term; the membership importer keeps history as given, without checks or moves; a write level on the memberships resource | Claude (#182) | accepted (owner) |
| D-0201 | 2026-12-06 | Portal invitations, online signup and staff-started applications (#183): one invitation service, hashed tokens valid 14 days; signup at `/join/<type code>/` only after an emailed code, before any record is made; staff invite a person to review an application or submit it for them; API endpoints for both | Claude (#183) | accepted (owner) |
| D-0202 | 2026-12-07 | Import screens (#184): upload, map, test run, run and history over `open_ams.imports.service`; row outcomes without cell values; the original file not kept; no new permission; no import API yet | Claude (#184) | accepted (owner) |
| D-0203 | 2026-12-07 | Duplicate review and merge screens (#185): one compare screen reached from Duplicates, Needs attention and "Merge with…"; staff choose the record and each differing value; what moves shown as counts; "Not a duplicate" dismisses the pair; no merge API | Claude (#185) | accepted (owner) |
| D-0204 | 2026-12-07 | Group screens and API (#186): rosters as of a date; terms ended, never deleted; group types and positions under Settings; `/api/v1/groups/` and its members, terms named by integer id under their group | Claude (#186) | accepted (owner) |
| D-0205 | 2026-12-07 | Staff notes, tasks and search (#187): new module `open_ams.staffwork`; notes staff-only, the author edits for 24 hours, anyone who adds notes may pin; tasks linked to any registered record, a My tasks tile, overdue tasks in Needs attention; the sidebar search finds people and organizations; no API for notes or tasks | Claude (#187) | accepted (owner) |
| D-0206 | 2026-12-06 | First-run setup (#198): the association and the first staff account at install, from the environment or a one-time setup screen; environment wins and is locked; the association stored in the database, `OPEN_AMS_ASSOCIATION` still overrides; organizations get a website field; supersedes D-0029's setting-only reading | Owner (four choices), Claude (the rest) | accepted (owner) |
| D-0207 | 2026-12-07 | Import mapping starts filled in (#199): a new upload is mapped by column names at once, rows matched on the first match key a mapped column fills (UUID, member number, email); refines D-0202's start step | Claude (#199) | accepted (owner) |
| D-0208 | 2026-12-07 | Membership screens (#200): Renew on a membership with a term; a term already over is confirmed with "Save anyway" and the status left to the daily job; Start an application says why no type is offered (refines D-0200, D-0201) | Claude (#200) | accepted (owner) |
| D-0209 | 2026-12-07 | Merge drops contact points the survivor already has; opt-outs carry over; the merge record lists kind and UUID, not values | Claude (#201) | accepted (owner) |
| D-0210 | 2026-12-07 | Organization people, task subjects and group search (#202): add a person from an organization's page by search then form; tasks name the record they are about; the search box finds groups, so `staffwork` moves above `groups` in the layers (refines D-0205) | Claude (#202) | accepted (owner) |
| D-0211 | 2026-12-07 | The directory opt-out stays available on the member page while the directory is off, with a line saying when it takes effect (#203; refines D-0193) | Claude (#203) | accepted (owner) |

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
- **Status:** the "primary or secondary" part is superseded by D-0035 (session 4); "a setting names this install's
  association" is superseded by D-0206 (the association is stored in the database; the setting still overrides it);
  the rest stands.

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
- **Status:** MFA settled by D-0078 and SSO out by D-0079 (session 7); API clients by D-0107 (session 9).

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

## D-0034: Membership types

- **Decision:** Membership types are data per association; layers add types through the registry. A type carries holder kind (person, organization, either), term rule and grace period, eligibility checks (core ones plus layer-registered ones), the requirements that apply, benefit flags (portal, directory, member prices, voting) and a link to its fee (session 5).
- **Reason:** Owner accepted the proposed answer to 4.1, session 4, 2026-11-27 ([`plan/06-memberships-and-requirements.md`](plan/06-memberships-and-requirements.md)).

## D-0035: Memberships in other associations

- **Decision:** A membership records which association it is with (an Organization of kind association; this install's by default). A person or organization may hold any number of memberships, here or elsewhere; the core sets no ranking or limit. Primary and secondary membership and every rule about them belong to industry layers, through a layer model linked to the membership and layer checks. Supersedes the "primary or secondary" part of D-0029.
- **Reason:** Owner's change to 4.1b, session 4, 2026-11-27: the core must not assume membership works the way REALTOR® membership does; acknowledge other memberships, leave their rules to layers, with minimal defaults ([`plan/06-memberships-and-requirements.md`](plan/06-memberships-and-requirements.md)).

## D-0036: Membership lifecycle

- **Decision:** Fixed states in code: applied, rejected, withdrawn, provisional, active, suspended, lapsed, terminated, resigned, deceased. Allowed moves are a table in code; reinstatement is a move back to active with its date. Every move goes through one service function (staff, jobs, imports, layers), is logged with from, to, reason code, note, who and effective date, can be dated ahead, and sends a signal. Layers map their own codes (M1 A/I/P) onto the core states.
- **Reason:** Owner accepted the proposed answer to 4.2, session 4, 2026-11-27 ([`plan/06-memberships-and-requirements.md`](plan/06-memberships-and-requirements.md)).

## D-0037: Terms and grace

- **Decision:** Each type uses a calendar term (fixed renewal date) or an anniversary term, with a term length. A grace period per type keeps the membership active and marked renewal due; when it ends a job moves the membership to lapsed. Terms are child rows of the membership so billing can link invoices to them.
- **Reason:** Owner accepted the proposed answer to 4.3, session 4, 2026-11-27 ([`plan/06-memberships-and-requirements.md`](plan/06-memberships-and-requirements.md)).

## D-0038: Applications

- **Decision:** An online application form per type, payment taken with the application, one staff approval step, optional checklist steps per type (orientation, board approval, documents). Admitted with steps open means provisional. Layer-registered application checks (NRDS, license) run on submission and before approval and inform staff; they do not reject on their own.
- **Reason:** Owner accepted the proposed answer to 4.4, session 4, 2026-11-27 ([`plan/06-memberships-and-requirements.md`](plan/06-memberships-and-requirements.md)). Covers research I-17.

## D-0039: Requirement engine

- **Decision:** Built-in rule types with settings (credit hours in a cycle, a named course in a cycle, a valid credential, a document on file; "paid" registered by billing); layers register more. No rule language. Cycles are fixed periods or rolling; a rule may have a new-member window. Rules attach to membership types; exemptions per type or per person with reason and dates. A stored status per person, rule and cycle (met, due, overdue, exempt), recalculated on change and nightly.
- **Reason:** Owner accepted the proposed answer to 4.5, session 4, 2026-11-27 ([`plan/06-memberships-and-requirements.md`](plan/06-memberships-and-requirements.md)). Covers research C-02 and I-09 in general form.

## D-0040: Evidence

- **Decision:** One evidence record: person, kind, hours, completion date, source (event, staff, import, outside sync, member submission), who entered it, optional file, link to what created it. Members may submit outside courses; they count after staff approval.
- **Reason:** Owner accepted the proposed answer to 4.6, session 4, 2026-11-27 ([`plan/06-memberships-and-requirements.md`](plan/06-memberships-and-requirements.md)).

## D-0041: Consequences

- **Decision:** Each rule has a schedule. Reminders before and after the deadline (default 90/60/30 days) are automatic. Sanctions (suspend, terminate) on set dates are prepared by a job as a batch that staff review and confirm; nothing is suspended or terminated without a person confirming. Reinstatement is suggested when an overdue requirement becomes met. Industry dates (NAR January 1 / March 1) are layer settings.
- **Reason:** Owner accepted the proposed answer to 4.7, session 4, 2026-11-27 ([`plan/06-memberships-and-requirements.md`](plan/06-memberships-and-requirements.md)). Covers research C-06.

## D-0042: Credentials

- **Decision:** A core credential record: person, type (license, designation, certification; code list), issuer, number, region, issue and expiry dates, status, source, when last checked. Expiry alerts use the requirement reminder schedule. Checks with outside issuers are layer adapters; manual entry always works.
- **Reason:** Owner accepted the proposed answer to 4.8, session 4, 2026-11-27 ([`plan/06-memberships-and-requirements.md`](plan/06-memberships-and-requirements.md)).

## D-0043: Letters of good standing and certificates

- **Decision:** Letters and certificates come from HTML templates rendered by WeasyPrint, from the portal or in staff batches. Good standing = active membership, no overdue requirement, no overdue balance, plus layer-registered checks. Each document has a check code and a public check page that shows only name, document type, date and validity.
- **Reason:** Owner accepted the proposed answer to 4.9, session 4, 2026-11-27 ([`plan/06-memberships-and-requirements.md`](plan/06-memberships-and-requirements.md)). Covers research I-07.

## D-0044: Customer ledger in the AMS

- **Decision:** The AMS keeps a customer ledger (products, dated prices, invoices with bill-to and per-member lines, payments, allocations, credits, credit notes, refunds, write-offs, balances); the general ledger stays in the accounting package and the AMS only posts to it. Invoice lines carry the service period, the membership term and the body collected for. Issued records are never edited: corrections are voids, credit notes, refunds or write-offs. Every money change goes through one ledger service that records who and why; totals and balances are computed, never typed.
- **Reason:** Owner accepted the proposed answers to 5.1, session 5, 2026-11-27, provisionally: the accountant has not reviewed it; building waits for that review ([`plan/07-money.md`](plan/07-money.md)).
- **Status:** provisional until the accountant reviews `plan/07-money.md`.

## D-0045: Money modules

- **Decision:** `billing` (customer ledger, bill runs, deposits, remittances) sits above `requirements`; `accounting` (account mapping, postings, connectors) sits above `billing`; the payment gateway interface and adapters are the platform package `open_ams.payments`. Proposed order people → groups → memberships → requirements → billing → events and accounting, confirmed in session 6. Billing links to what was sold through a generic source reference.
- **Reason:** Owner accepted the proposed answer for the module layout, session 5, 2026-11-27, provisionally: the accountant has not reviewed it; building waits for that review ([`plan/07-money.md`](plan/07-money.md)).
- **Status:** provisional until the accountant reviews `plan/07-money.md`.

## D-0046: Accounting hand-off

- **Decision:** One posting connector interface in `accounting`. First a general journal file export (layouts per target package from its documentation), then a live QuickBooks Online connection (OAuth 2.0, journal entries, no customers created in QuickBooks by default). QuickBooks Desktop gets the file export only. Other packages are adapters. The accountant names the packages.
- **Reason:** Owner accepted the proposed answer to 5.2, session 5, 2026-11-27, provisionally: the accountant has not reviewed it; building waits for that review ([`plan/07-money.md`](plan/07-money.md)).
- **Status:** provisional until the accountant reviews `plan/07-money.md`.

## D-0047: Postings

- **Decision:** One balanced summary posting per day or per deposit batch, by account; each source row is posted exactly once and records its posting; a sent posting is locked and late changes go into the next one; failed sends stay queued and show to staff. Detail stays in AMS reports.
- **Reason:** Owner accepted the proposed answer to 5.3, session 5, 2026-11-27, provisionally: the accountant has not reviewed it; building waits for that review ([`plan/07-money.md`](plan/07-money.md)).
- **Status:** provisional until the accountant reviews `plan/07-money.md`.

## D-0048: Account mapping

- **Decision:** Each product maps to an income (or liability, or deferred revenue) account and an optional class; payment methods to clearing accounts; processor fees and write-offs to expense accounts. A default account catches the unmapped and the staff queue lists them before posting. The AMS does not manage the chart of accounts.
- **Reason:** Owner accepted the proposed answer to 5.4, session 5, 2026-11-27, provisionally: the accountant has not reviewed it; building waits for that review ([`plan/07-money.md`](plan/07-money.md)).
- **Status:** provisional until the accountant reviews `plan/07-money.md`.

## D-0049: Money collected for other bodies

- **Decision:** A product may name the body it is collected for (an association Organization) and a liability account. Remittances record payments out to that body and the lines they cover, including amounts split at source by a processor; reports show collected, remitted and owed per body. Refunds of remitted amounts show as owed back. General core feature for any federated industry.
- **Reason:** Owner accepted the proposed answer to 5.5, session 5, 2026-11-27, provisionally: the accountant has not reviewed it; building waits for that review ([`plan/07-money.md`](plan/07-money.md)).
- **Status:** provisional until the accountant reviews `plan/07-money.md`.

## D-0050: Deferred revenue

- **Decision:** Every invoice line records its service period. A setting (off by default) posts lines paid ahead of their period to deferred revenue and recognises them monthly.
- **Reason:** Owner accepted the proposed answer to 5.6, session 5, 2026-11-27, provisionally: the accountant has not reviewed it; building waits for that review ([`plan/07-money.md`](plan/07-money.md)).
- **Status:** provisional until the accountant reviews `plan/07-money.md`.

## D-0051: Bill runs, proration and late fees

- **Decision:** Bill runs are built as drafts by a job, reviewed and then issued (numbered and sent); anniversary renewals come from a daily job. Proration per type: none, monthly (default), quarterly or daily, optional whole-dollar rounding and a late-join cut-off; layers may register proration rules. Late fees per type (amount or percentage, days after due) are prepared as a batch that staff confirm. Reminders are automatic. Billing registers the "paid" requirement rule; good standing checks for an overdue balance. An application creates its invoice and takes payment; rejection or withdrawal offers refund or credit.
- **Reason:** Owner accepted the proposed answer to 5.7, session 5, 2026-11-27, provisionally: the accountant has not reviewed it; building waits for that review ([`plan/07-money.md`](plan/07-money.md)).
- **Status:** provisional until the accountant reviews `plan/07-money.md`.

## D-0052: Payments, deposits and payouts

- **Decision:** Payments go through the `open_ams.payments` gateway interface, Stripe first. Card data never touches our servers (hosted page or embedded fields; we store gateway IDs only). Cards and ACH (pending until cleared). Saved methods at Stripe, opt-in autopay with recorded consent, retries on failure; payment plans of 2 to 12 instalments if the type allows. The association pays processing fees by default; surcharges an option off by default, subject to card and state rules. Webhooks verified and idempotent, nightly comparison with the gateway. Staff enter cheques and cash into deposit batches that lock on close. Stripe payouts are fetched with their transactions; a payout report per payout; fees posted as expense.
- **Reason:** Owner accepted the proposed answer to 5.8, 5.9 and 5.10, session 5, 2026-11-27, provisionally: the accountant has not reviewed it; building waits for that review ([`plan/07-money.md`](plan/07-money.md)).
- **Status:** provisional until the accountant reviews `plan/07-money.md`.

## D-0053: Refunds, credits, write-offs and voids

- **Decision:** Each money action is its own permission, goes through the ledger service with a reason code and note, and shows on the member page; refunds go to the original method where possible; optional second approval above an amount (off by default).
- **Reason:** Owner accepted the proposed answer to 5.11, session 5, 2026-11-27, provisionally: the accountant has not reviewed it; building waits for that review ([`plan/07-money.md`](plan/07-money.md)).
- **Status:** provisional until the accountant reviews `plan/07-money.md`.

## D-0054: NAR eCommerce

- **Decision:** NAR eCommerce is not a replacement for the core gateway. The core covers it with products collected for other bodies and remittances (D-0049), including processor-split remittances; the REALTOR® layer adds dues products, remittance dates and an eCommerce adapter once session 8 finds out how vendors connect.
- **Reason:** Owner accepted the proposed answer to 5.13 after checking NAR and state association pages, session 5, 2026-11-27, provisionally: the accountant has not reviewed it; building waits for that review ([`plan/07-money.md`](plan/07-money.md)).
- **Status:** superseded by D-0089 (session 8): eCommerce is a gateway adapter, not "a gateway or a remittance channel".

## D-0055: Sales tax in the core

- **Decision:** Sales tax is in scope and handled by the core `billing` module. Products have a tax category (code list; dues and donations non-taxable by default). Jurisdictions with dated rates per category; sourcing per category (association location by default, event venue, ship-to address). A tax calculation interface with a built-in rate-table engine and optional adapters for outside tax services. Tax is calculated on drafts and frozen at issue as one tax line per jurisdiction; rounding and tax-inclusive pricing are settings. Exemptions per person or organization with a certificate on file and expiry, or per line with permission and reason. Corrections reverse tax proportionally. Tax collected is a liability per jurisdiction in the postings; a tax report per jurisdiction and period. Filing and paying the authority stay outside the AMS.
- **Reason:** Owner's change to 5.12, session 5, 2026-11-27 (the proposal was "out of scope at first"): sales tax should be in scope and handled by the core app ([`plan/07-money.md`](plan/07-money.md)). The AMS is where taxable sales happen.
- **Status:** that sales tax is core is accepted; the details are provisional until the accountant reviews `plan/07-money.md` (question 9).

## D-0056: Module order and notifications

- **Decision:** Core module order: people → groups → memberships → requirements → billing → events, with accounting above billing (D-0045). Events creates invoice lines and evidence through the billing and requirements services; neither imports events. Communications is the platform piece `open_ams.notifications`, below every module; senders register their message kinds and merge fields.
- **Reason:** Owner accepted the proposed order, session 6, 2026-11-27, settling the question left open in sessions 3 and 5 ([`plan/08-events-and-communications.md`](plan/08-events-and-communications.md)). Billing, requirements and memberships all send messages, so sending must sit below them.

## D-0057: Events, courses and sessions

- **Decision:** One Event model with a type (code list); a class is an event that offers credits. A course is a catalogue record (credit hours per credit type, approving body, approval number, partial credit allowed); each run is an Event linked to it. An event has one or more sessions; attendance and credits are per session. Group meetings are events linked to the group. Tracks and recurrence later; "copy event" for repeat classes.
- **Reason:** Owner accepted the proposed answer to 6.1 and 6.2, session 6, 2026-11-27 ([`plan/08-events-and-communications.md`](plan/08-events-and-communications.md)).

## D-0058: Registration

- **Decision:** Ticket types are billing products with dated prices, optionally limited to membership types (member and non-member prices); capacity per event and ticket type; waitlist with expiring offers; registration questions as custom fields; cancellation cutoff and a refund policy per event (full, partial, fee, credit only) through the ledger service; event cancellation refunds or credits in a staff-confirmed batch; group registration on one invoice; non-members register as Persons without a membership. Guests later.
- **Reason:** Owner accepted the proposed answer to 6.3, session 6, 2026-11-27 ([`plan/08-events-and-communications.md`](plan/08-events-and-communications.md)).

## D-0059: Credits

- **Decision:** Credit types are a code list; layers add theirs. Staff close a class roster; closing creates one evidence record per person and credit type with source "event attendance". Corrections go through the requirements service. Completion certificates and transcripts use the D-0043 templates.
- **Reason:** Owner accepted the proposed answer to 6.4, session 6, 2026-11-27 ([`plan/08-events-and-communications.md`](plan/08-events-and-communications.md)). Covers research C-08.

## D-0060: Check-in and virtual events

- **Decision:** Check-in by a QR code carrying a random token, scanned in the staff UI, and a staff list with one-tap check-in and walk-ins. Virtual sessions have a meeting link shown only to registrants; attendance is imported through the import framework (D-0032) with a minimum-minutes setting. Self check-in and live Zoom/Teams integration later.
- **Reason:** Owner accepted the proposed answer to 6.5 and 6.6, session 6, 2026-11-27 ([`plan/08-events-and-communications.md`](plan/08-events-and-communications.md)).

## D-0061: Instructors and sponsors

- **Decision:** Instructors are Persons with a role on an event or session; regulator approval of instructors is a credential the course can require. Sponsors are Organizations with a sponsor level; sponsorship fees are billing products. Instructor pay later.
- **Reason:** Owner accepted the proposed answer to 6.7, session 6, 2026-11-27 ([`plan/08-events-and-communications.md`](plan/08-events-and-communications.md)).

## D-0062: Message records and delivery backends

- **Decision:** Every message is stored first as a message record: kind, topic, recipient, template key and version, merge data as JSON, rendered content when rendered locally, batch, delivery status. A delivery backend interface, chosen in settings and per message kind or topic: direct (django-anymail or SMTP, default), provider templates (template ID plus JSON merge data in batches), and hand-off (message records as versioned JSON to an outside system by webhook or file, status back by webhook). Sending is a throttled, chunked, resumable background job; each record is handed off once (idempotent by UUID). The JSON format is documented and versioned.
- **Reason:** Owner's change to 6.8, session 6, 2026-11-27 ([`plan/08-events-and-communications.md`](plan/08-events-and-communications.md)): the proposal sent transactional email ourselves; at some scales even transactional email is large, so all email, transactional included, must be able to go through an adapter to an outside system, with messages kept in the application as JSON.

## D-0063: Delivery events and sending domain

- **Decision:** Delivery events arrive by webhook, verified, stored and processed idempotently (as D-0052). A hard bounce or complaint marks the EmailAddress undeliverable and lists it in the staff queue. A staff page checks the sending domain's SPF, DKIM and DMARC before the first send.
- **Reason:** Owner accepted the proposed answer to 6.8, session 6, 2026-11-27 ([`plan/08-events-and-communications.md`](plan/08-events-and-communications.md)). Gmail and Yahoo require authenticated domains and one-click unsubscribe from bulk senders.

## D-0064: Message templates

- **Decision:** Staff-editable message templates (subject, HTML and text bodies) per message kind; defaults ship with the code and layers add theirs. Senders register merge fields; templates are checked against them on save. Templates run in Django's engine with a restricted set of tags and filters, as for the PDF documents (D-0043).
- **Reason:** Owner accepted the proposed answer to 6.8 (templates, raised during the session), session 6, 2026-11-27 ([`plan/08-events-and-communications.md`](plan/08-events-and-communications.md)).

## D-0065: Bulk email and list sync

- **Decision:** Newsletters and campaigns stay in the association's email marketing tool. Saved lists sync one way to Mailchimp or Constant Contact through an adapter, with unsubscribes coming back. Staff may send small messages from the AMS (limit a setting, default 500 recipients) through the same records, backends and preference checks.
- **Reason:** Owner accepted the proposed answer to 6.9, session 6, 2026-11-27 ([`plan/08-events-and-communications.md`](plan/08-events-and-communications.md)). Follows D-0006 and D-0010.

## D-0066: Subscription topics and unsubscribe

- **Decision:** One subscription topic model (code list), each topic required or optional, checked by every sender including list sync; every message kind has a topic. Optional messages carry one-click unsubscribe (RFC 8058 headers; the link is in the hand-off JSON too) and the association's postal address. Opt-outs are per person and topic with when and how. Contact-point flags (D-0027) stay for post, phone and SMS. Layers map their flags (M1 STOP_EMAIL_FLAG) onto topics.
- **Reason:** Owner accepted the proposed answer to 6.10, session 6, 2026-11-27 ([`plan/08-events-and-communications.md`](plan/08-events-and-communications.md)). Meets CAN-SPAM and the mailbox providers' sender rules.

## D-0067: SMS and calendar feeds

- **Decision:** SMS comes later as another notification backend; the "no texts" flag is kept meanwhile. iCal: a public feed of public events (and visible groups' meetings), a personal feed of the member's registrations at a resettable secret URL, and an .ics per event.
- **Reason:** Owner accepted the proposed answer to 6.11 and 6.12, session 6, 2026-11-27 ([`plan/08-events-and-communications.md`](plan/08-events-and-communications.md)).

## D-0068: Staff member page and search

- **Decision:** Our own member page inside the Wagtail admin: header with status badges and alerts; tabs for overview, memberships, money, requirements and credentials, events and transcript, groups and relationships, communications, history; notes and a light task model (assignee, due date, link to any record; not a workflow engine). Organizations get the same page. Layers add tabs and panels through the hooks registry. One global staff search over names, emails, phones, member and license numbers with PostgreSQL full-text and trigram search; layers add identifiers.
- **Reason:** Owner accepted the proposed answer to 7.1, session 7, 2026-11-27 ([`plan/09-experience-and-reporting.md`](plan/09-experience-and-reporting.md)). Tasks and global search were added during the session.

## D-0069: Work queues

- **Decision:** One "Needs attention" view filtered by kind, assignee and age. Modules register queue sources (queries returning records needing a person, with a link to resolve them); items are computed, and a small table stores only assignment, snooze and done. First sources: applications, failed payments, unmatched deposits, undeliverable addresses, requirement problems and pending evidence, duplicate pairs, import errors, failed webhooks and jobs.
- **Reason:** Owner accepted the proposed answer to 7.2, session 7, 2026-11-27 ([`plan/09-experience-and-reporting.md`](plan/09-experience-and-reporting.md)).

## D-0070: Reporting catalogue

- **Decision:** Reporting is a platform piece, `open_ams.reporting`, below every module. Modules and layers register sources (row kinds), their fields (stable key, label, type, filter/group/sum flags; computed fields as ORM expressions) and relations; custom fields join automatically. Fields and sources can require a permission, applied to viewing, filtering and export. Field keys are a public interface with a deprecation policy and automatic rewrite of saved definitions; every field has a generated test.
- **Reason:** Owner's change to 7.5, session 7, 2026-11-27 ([`plan/09-experience-and-reporting.md`](plan/09-experience-and-reporting.md)): custom reports will be widely used and must be done well; saved lists, standard reports, the builder, dashboards and queues all need one well-built description of what can be reported on.

## D-0071: Saved lists

- **Decision:** A saved list is a source plus a structured filter stored as versioned JSON (never SQL): conditions on catalogue fields including related ones, AND/OR groups, relative dates. Dynamic or static snapshot; private, shared with roles or with all staff, in folders. Lists drive screen views, CSV and Excel export, bulk actions (staff-confirmed as in D-0036), small sends and list sync (D-0065).
- **Reason:** Owner accepted the proposed answer to 7.3, session 7, 2026-11-27 ([`plan/09-experience-and-reporting.md`](plan/09-experience-and-reporting.md)).

## D-0072: Report builder

- **Decision:** We build our own report builder. A report definition (versioned JSON, checked against the catalogue) has a source, filter, columns across relations, grouping, summaries (count, distinct, sum, average, min, max, subtotals, totals), sort, run-time parameters, an optional as-of date for sources with dated history, and an optional chart; list, summary and cross-tab shapes. Step-by-step htmx editor with live preview; standard reports are copyable definitions; drill-down from numbers to lists. Compiled to ORM querysets with permissions and a statement timeout; big runs as background jobs with kept results; CSV, Excel, PDF; sharing like saved lists; scheduled delivery as a permission-checked link through notifications; runs logged; definitions versioned with migrations and an upgrade check that lists broken reports. No free SQL, page designer or general BI tool.
- **Reason:** Owner's change to 7.5, session 7, 2026-11-27 ([`plan/09-experience-and-reporting.md`](plan/09-experience-and-reporting.md)). The proposal was saved lists plus CSV plus an outside tool, with no builder; the owner expects custom reports to be among the most used features, so they are built in and designed with care.

## D-0073: Reporting views for outside tools

- **Decision:** An optional `reporting` schema of documented, versioned database views (one per catalogue source, columns named by field key), read by a read-only database user; raw tables are not offered. Permissioned fields are left out or put in views for a separate database role. Changes follow the catalogue's deprecation rules.
- **Reason:** Owner accepted the proposed answer to 7.5, session 7, 2026-11-27 ([`plan/09-experience-and-reporting.md`](plan/09-experience-and-reporting.md)). (the outside-tool part, kept beside the builder); views rather than raw tables so migrations do not break outside reports.

## D-0074: Standard reports and dashboard

- **Decision:** The Appendix C reports, made generic (membership, financial, requirements, education, communications, groups), ship as report definitions; layers add theirs (the REALTOR® layer: COE, Fair Housing, unreported licensees, RPAC). The staff home dashboard shows tiles built from report definitions: members by status and type, joins and drops, renewal progress against last year, money received and receivables, requirements at risk, upcoming events, queue counts, own tasks and favourite reports; each links to its rows; users arrange their tiles; layers add tiles.
- **Reason:** Owner accepted the proposed answer to 7.4 and 7.6, session 7, 2026-11-27 ([`plan/09-experience-and-reporting.md`](plan/09-experience-and-reporting.md)).

## D-0075: Member portal and broker role

- **Decision:** A mobile-first portal: profile, contact details and topic preferences; dues, invoices, payment and autopay (at the processor); registrations, tickets, transcript and certificates; credentials, requirement status and evidence upload; letters; groups; join application and renewal; personal calendar feed; layer pages. Broker and office access is a portal role granted by a Relationship role on an Organization: see related people and their status and invoices, pay for several in one payment, register a group. REALTOR® details in session 8.
- **Reason:** Owner accepted the proposed answer to 7.7 and 7.8, session 7, 2026-11-27 ([`plan/09-experience-and-reporting.md`](plan/09-experience-and-reporting.md)).

## D-0076: Website and directory

- **Decision:** The public website is an optional module, `open_ams.website` (Wagtail pages, members-only pages, event pages from the events module, simple forms by Wagtail's form builder); Wagtail is always installed as the staff shell. The portal stands alone at `/portal/`. The member directory is a portal page, an embeddable snippet and an API endpoint, with per-person opt-out and settings for fields shown; layers add searches.
- **Reason:** Owner accepted the proposed answer to 7.9, session 7, 2026-11-27 ([`plan/09-experience-and-reporting.md`](plan/09-experience-and-reporting.md)).

## D-0077: Theming and accessibility

- **Decision:** Logo, colours and fonts in settings as CSS custom properties (no build step), contrast checked on save; full template overrides. WCAG 2.2 AA for the portal, website and our staff views; axe checks in the Playwright tests and a manual keyboard and screen reader check before each release.
- **Reason:** Owner accepted the proposed answer to 7.10 and 7.11, session 7, 2026-11-27 ([`plan/09-experience-and-reporting.md`](plan/09-experience-and-reporting.md)).

## D-0078: Member and staff logins

- **Decision:** django-allauth: email and password, login by emailed code or link, passkeys; Google and Microsoft sign-in optional by setting, linked by verified email to the existing user. MFA (TOTP or passkey) required for staff, optional for members. Settles the MFA part of D-0031; other security settings stay in session 9.
- **Reason:** Owner accepted the proposed answer to 7.12, session 7, 2026-11-27 ([`plan/09-experience-and-reporting.md`](plan/09-experience-and-reporting.md)). Passkeys were added during the session.

## D-0079: SSO out

- **Decision:** The AMS can be an OIDC provider (django-oauth-toolkit), built when a layer needs it; SAML later as an adapter. The shared user ID is the Person UUID, and claims come from registered providers so layers can add theirs.
- **Reason:** Owner accepted the proposed answer to 7.13, session 7, 2026-11-27 ([`plan/09-experience-and-reporting.md`](plan/09-experience-and-reporting.md)).

## D-0080: JSON report output

- **Decision:** Every report and saved list can be output as JSON, beside CSV, Excel and PDF, in a documented, versioned layout: metadata (definition key and version, run ID and time, as-of date, parameters, row count), columns (field key, label, type), rows keyed by field key, summaries and totals. Money and decimals as strings, dates and times in ISO 8601 (UTC, time zone named). NDJSON for large results. Field keys follow the catalogue's deprecation rules (D-0070).
- **Reason:** Owner's addition to session 7, 2026-11-27 ([`plan/09-experience-and-reporting.md`](plan/09-experience-and-reporting.md)): reports must have a JSON output for other systems.

## D-0081: Published reports

- **Decision:** A report or saved list can be published: stable URLs per format under `/api/v1/reports/<key>/`, and stored, unchanging runs with IDs, pruned by count or age. Refresh is hybrid: `GET latest` answers at once, re-running first when the result is older than the report's maximum age and the run is small, otherwise returning the stale result and starting a background run; `POST run` starts a run and returns `202` with the run URL. ETags and Cache-Control; concurrent identical requests share a run; per-client rate limits. Access by API client tokens scoped read-only to named reports; a report runs with its publisher's permissions and stops (and is queued for staff) if they lose them; secret URLs only for reports with no personal-data fields; websites and dashboards fetch on the server side. Finished runs can be pushed to webhook targets as signed POSTs (metadata and links, or the body under a size limit), with retries and idempotency as in D-0062. Delta outputs and writing runs to storage later.
- **Reason:** Owner's addition to session 7, 2026-11-27 ([`plan/09-experience-and-reporting.md`](plan/09-experience-and-reporting.md)): reports as optionally repeatable processes that emit JSON and other formats and update when a URL is called. The owner chose the callers (other systems, website and dashboards, staff; not anonymous public), the hybrid refresh, scoped API tokens and webhook push.

## D-0082: M1 work through one adapter

- **Decision:** The REALTOR® layer talks to M1 only through an `M1Adapter` interface with three implementations: a file adapter (M1 layouts and NAR data extract files through the import framework), a mock adapter (the API client against a mock M1 server) and an API adapter (the same client against NAR's test or production address, switched on when access exists). The client follows NAR's M1 Developers Guide: Basic auth, GET before PATCH with test/replace pairs, 600 calls per 60 seconds shared across the install. The mock is built from the `mock1_server` in the owner's `frankenmock` repository (the newest version of `mock_one`; Flask; upgraded, given a license, and extended with the SUB queue, data extracts, Fair Housing, education, dues payments and the rate limit); it stays a separate repository and development tool, run as a container in tests. NAR's guide text is not copied into open-ams. The Azure Service Bus client for the SUB queue is an optional dependency of the layer. D-0005 stands.
- **Reason:** Owner's answer to 8.1 (no M1 access, none expected for now) and acceptance of the proposed answer to 8.2, session 8, 2026-11-27 ([`plan/10-realtor-layer.md`](plan/10-realtor-layer.md)). The owner pointed to `mock_one` and then to `mock1_sync_mvp` and `frankenmock`: `frankenmock` holds the newest mock, which already covers most of the member, office and association services, and a sync prototype kept as reference code; `mock_one` holds the developers guide chapters that answer the research's open M1 questions.

## D-0083: M1 mapping

- **Decision:** `MEMBER` maps to Person + `RealtorProfile` + Membership (type and A/I/P status mapped); `MEMBER_SECONDARY` to a second Membership with primary/secondary on `RealtorMembership`; member addresses, emails and phones to core contact points; designations and certifications to core credentials (source M1); COE, Fair Housing and education to evidence; dues payments to a layer record linked to invoice lines and remittances; demographics, languages and military service to restricted layer fields; `OFFICE` to Organization + `OfficeProfile` (main office as parent, DR as a Relationship role); `OFFICE_SECONDARY` to a Relationship; `ASSOCIATION` to a federation Organization. Layer records keep M1 keys and last-changed by/at.
- **Reason:** Owner accepted the proposed answer to 8.3, session 8, 2026-11-27 ([`plan/10-realtor-layer.md`](plan/10-realtor-layer.md)).

## D-0084: Field rights from M1 access codes

- **Decision:** Each mapped field carries its M1 access code: code 2 fields are editable by the member in the portal (and by staff on request), code 3 by staff of the primary association (read-only to secondary associations), codes 4 to 8 are read-only and change only by inbound sync. Applied by the field-level permission mechanism from session 9.
- **Reason:** Owner accepted the proposed answer to 8.4, session 8, 2026-11-27 ([`plan/10-realtor-layer.md`](plan/10-realtor-layer.md)).

## D-0085: M1 sync design

- **Decision:** Core signals create outbound items per M1 record, coalesced while waiting and sent in order per member (GET, PATCH test/replace or POST), retried with backoff on network and server errors; a failed test is a conflict. Inbound messages from the SUB queue (or files) are stored as inbound items and applied by field rights; a differing change to a field we own is a conflict. Conflicts go to the staff queue with both values. Every exchange is logged as a reporting catalogue source. A scheduled data extract (or uploaded file) drives a reconciliation report of members, offices, COE, Fair Housing and dues.
- **Reason:** Owner accepted the proposed answer to 8.5, session 8, 2026-11-27 ([`plan/10-realtor-layer.md`](plan/10-realtor-layer.md)); refined from the developers guide (PATCH tests, SUB queue, extracts).

## D-0086: COE and Fair Housing rules

- **Decision:** Two course-in-a-cycle rules (D-0039) with settings: 2.5 hours, fixed three-year cycles (cycle 8 is 2025 to 2027), a new-member window, exempt types (Emeritus), sanctions on January 1 (suspend) and March 1 (terminate) as staff-confirmed batches, an optional reinstatement fee. Our completions are sent to M1 as COEC/COEN with the cycle number; NAR's course completions arrive by the SUB queue. Dates are checked against NAR's current policy text before building.
- **Reason:** Owner accepted the proposed answer to 8.6, session 8, 2026-11-27 ([`plan/10-realtor-layer.md`](plan/10-realtor-layer.md)). Dates were confirmed only from association pages, not the NAR Policy Manual.

## D-0087: State licences

- **Decision:** Licences are core credentials entered by hand first. Later one state's public licensee file is the pattern for a credential check adapter (match by number and name, differences to the staff queue). The state is the first pilot's.
- **Reason:** Owner accepted the proposed answer to 8.7, session 8, 2026-11-27 ([`plan/10-realtor-layer.md`](plan/10-realtor-layer.md)).

## D-0088: Offices and Designated REALTORS®

- **Decision:** Offices are Organizations with main/branch parents under a firm. One Designated REALTOR® per firm as a dated Relationship role with the broker portal role. The DR certifies the firm's licensees yearly in the portal (or staff upload it, or a state's unreported-licensee list is imported); the bill run adds a non-member licensee line per unreported licensee to the DR's invoice (price and mid-year credit are settings); licensees in a named limited-function referral office are exempt; a report shows counts per firm. The non-member salesperson count goes to M1.
- **Reason:** Owner accepted the proposed answer to 8.8, session 8, 2026-11-27 ([`plan/10-realtor-layer.md`](plan/10-realtor-layer.md)).

## D-0089: NAR eCommerce as a gateway adapter

- **Decision:** Supersedes D-0054. NAR eCommerce is a payment gateway adapter in `open_ams.payments` beside Stripe: the member pays on NAR's hosted page, the payment is split at source, and the adapter records the state and national shares as remittances settled by the processor (D-0049). eCommerce invoicing records arriving by the M1 SUB queue are matched to our invoices. Local, state and national dues are layer products (state and national held for others); NAR's proration of national dues is a layer proration rule. Only NAR's hosted checkout (or its JavaScript tokenizer) is used, never the External Interface's raw card calls; one payment splits across up to 6 associations or bank accounts. Credentials come from NAR through poesupport@nar.realtor with a signed eCommerce agreement. Designed now, built when access exists; until then Stripe or cheques with manual remittances.
- **Reason:** Owner's answer to 8.9, session 8, 2026-11-27 ([`plan/10-realtor-layer.md`](plan/10-realtor-layer.md)): eCommerce is a standard payment portal like Stripe that we will support; there is no access for now.
- **Status:** provisional until the accountant reviews `plan/07-money.md` (with D-0049).

## D-0090: MLS and lockbox

- **Decision:** Regional MLSs and lockbox vendors get member status from published reports with scoped tokens or webhook pushes (D-0081) and logins through SSO (D-0079). MLS fields from M1 are read-only layer fields. Vendor adapters wait for a pilot.
- **Reason:** Owner accepted the proposed answer to 8.10, session 8, 2026-11-27 ([`plan/10-realtor-layer.md`](plan/10-realtor-layer.md)).

## D-0091: RPAC

- **Decision:** An RPAC contribution is a donation product collected for the state association's PAC (a liability, never income), offered as an optional, separate line on the dues invoice with a disclosure text; paid from personal funds only (never on an organization's invoice or payment); offered only to membership types marked solicitable (not affiliates by default); forwarded on a remittance schedule (weekly by default) with a not-yet-forwarded report; donor name, address, employer and occupation (above a threshold), amount and date kept for donor reports. Rules are checked again before building.
- **Reason:** Owner accepted the proposed answer to 8.11, session 8, 2026-11-27 ([`plan/10-realtor-layer.md`](plan/10-realtor-layer.md)), with the federal PAC rules NAR describes added.

## D-0092: Find a REALTOR® and the marks

- **Decision:** The layer adds a Find a REALTOR® directory search (active members not opted out) and shows designations from credentials. The REALTOR® marks appear only in the layer, as NAR's Membership Marks Manual allows; the project's name and logo never use them or suggest endorsement. The owner asks NAR's legal team about software use before going public.
- **Reason:** Owner accepted the proposed answer to 8.12, session 8, 2026-11-27 ([`plan/10-realtor-layer.md`](plan/10-realtor-layer.md)).

## D-0093: Ethics complaints and arbitration

- **Decision:** Later (research N-03). Until then a restricted note type and a "has an open case" flag on the member page.
- **Reason:** Owner accepted the proposed answer to 8.13, session 8, 2026-11-27 ([`plan/10-realtor-layer.md`](plan/10-realtor-layer.md)).

## D-0094: Single server

- **Decision:** Docker Compose with four services (web, worker, PostgreSQL, Caddy for TLS), named volumes and one `.env`, in `deploy/compose/`. Minimum server 2 CPUs, 4 GB memory, 40 GB disk, confirmed by the load test (D-0104). PostgreSQL 18 is supported at the start; 19 is added once CloudNativePG supports it, so both deployment paths run the same version. An outside PostgreSQL server may replace the `db` service.
- **Reason:** Owner accepted the proposed answer to 9.1, session 9, 2026-11-27 ([`plan/11-operations.md`](plan/11-operations.md)).

## D-0095: Kubernetes

- **Decision:** A Helm chart in `deploy/helm/`: web and worker Deployments, a migration Job as a pre-upgrade hook, an Ingress, settings from a Secret. The chart installs no database: a cloud-managed PostgreSQL or CloudNativePG, both documented. Files on S3-compatible storage; several web pods need the optional Redis or Valkey cache. No feature depends on Kubernetes.
- **Reason:** Owner accepted the proposed answer to 9.2, session 9, 2026-11-27 ([`plan/11-operations.md`](plan/11-operations.md)).

## D-0096: Hosted option

- **Decision:** One namespace, database and database user per association on shared PostgreSQL servers; per-association domains, backups and restore; one fleet upgrade script that runs a release on every association in order and stops at the first failed migration. An operations kit built only if the hosted service goes ahead; nothing in the application.
- **Reason:** Owner accepted the proposed answer to 9.3, session 9, 2026-11-27 ([`plan/11-operations.md`](plan/11-operations.md)).

## D-0097: Backups and restore

- **Decision:** One server: a nightly `pg_dump` plus media files, encrypted with a key the association holds, sent to S3-compatible storage off the server; 30 dailies and 12 monthlies by default. Kubernetes: WAL archiving for point-in-time recovery plus the nightly logical dump. A documented restore script that reports key row counts; the docs ask for a test restore every quarter. A missed backup goes to the work queue.
- **Reason:** Owner accepted the proposed answer to 9.4, session 9, 2026-11-27 ([`plan/11-operations.md`](plan/11-operations.md)).

## D-0098: Upgrades

- **Decision:** Migrations that need no downtime (add, fill in the background, constrain later; no rename or drop in the release that stops using a column). Never a manual SQL step: everything is a migration or a management command run by the migration job. Release notes list every migration, slow ones and changed settings. Supported paths: each minor version to the next and one LTS line to the next.
- **Reason:** Owner accepted the proposed answer to 9.5, session 9, 2026-11-27 ([`plan/11-operations.md`](plan/11-operations.md)).

## D-0099: Monitoring

- **Decision:** Structured JSON logs to standard output with request and user IDs and no personal data; a Prometheus `/metrics` endpoint kept off the public ingress or behind a token; `/healthz` and `/readyz`; an optional Sentry-compatible error service with personal data scrubbed. Failed and stuck jobs appear in the staff work queue.
- **Reason:** Owner accepted the proposed answer to 9.6, session 9, 2026-11-27 ([`plan/11-operations.md`](plan/11-operations.md)).

## D-0100: Security baseline

- **Decision:** From the first release: passwords of at least 12 characters checked against a breached-password list, no forced rotation; MFA for staff (D-0078); lockout after repeated failures and rate limits on login, reset, code login and the API; staff sessions end after 8 hours or 30 minutes idle, member sessions after 2 weeks (settings); secure cookies, sessions ended on password change; HSTS, CSP (Django's built-in support), frame and referrer policies; pip-audit, image and secret scans and automated dependency updates in CI; `SECURITY.md` with private reporting through GitHub security advisories.
- **Reason:** Owner accepted the proposed answer to 9.7, session 9, 2026-11-27 ([`plan/11-operations.md`](plan/11-operations.md)).

## D-0101: Personal data

- **Decision:** The reporting catalogue marks sensitive fields (birth date, gender, demographics, self-identified languages, military service, private notes, ethics case notes); seeing one needs a separate permission everywhere (member page, lists, reports, exports, API). Sensitive fields are off until an association turns them on. Full-disk and backup encryption and TLS everywhere; no per-column encryption. Members download their own data as JSON from the portal. A deletion request anonymises the person; money records, memberships and history stay linked to the anonymised record. Requests are logged.
- **Reason:** Owner accepted the proposed answer to 9.8, session 9, 2026-11-27 ([`plan/11-operations.md`](plan/11-operations.md)).

## D-0102: Payment cards

- **Decision:** Card data never touches our servers (D-0052, D-0089). For SAQ A's script criterion (PCI DSS v4.0.1), pages holding a payment frame send a strict CSP and load only our scripts with subresource integrity; the rest of the site sends a CSP too. The docs give associations an SAQ A walk-through, checked against current PCI SSC guidance before the payments release.
- **Reason:** Owner accepted the proposed answer to 9.9, session 9, 2026-11-27 ([`plan/11-operations.md`](plan/11-operations.md)).

## D-0103: Testing and CI

- **Decision:** GitHub Actions runs `tools/check.sh` (ruff, pytest, import-linter, migration checks) against a PostgreSQL service container. Playwright tests for join, renew and pay, event registration and the staff bill run. An invented demo data generator (a management command, any size) from the first models; it also feeds the load test and the demo site. A tag builds, scans, signs (cosign) and publishes the image to GHCR with an SBOM.
- **Reason:** Owner accepted the proposed answer to 9.10, session 9, 2026-11-27 ([`plan/11-operations.md`](plan/11-operations.md)).

## D-0104: Load target

- **Decision:** On the minimum server with 10,000 demo members: 5,000 payments and 20,000 portal logins in one day, a fifth of them in the peak hour; 95% of pages under 500 ms at that peak; a 10,000-invoice bill run finishes within an hour in the background without breaking the page target. Measured with Locust on the skeleton and before each release with money in it. If the minimum server misses, the minimum size changes, not the target.
- **Reason:** Owner accepted the proposed answer to 9.11, session 9, 2026-11-27 ([`plan/11-operations.md`](plan/11-operations.md)).

## D-0105: SOC 2

- **Decision:** No SOC 2 work before there are hosted customers. The audit trail, access logs, change history and documented backup, restore and upgrade procedures keep it possible later.
- **Reason:** Owner accepted the proposed answer to 9.12, session 9, 2026-11-27 ([`plan/11-operations.md`](plan/11-operations.md)).

## D-0106: Permissions model

- **Decision:** One permission service with three levels. Action permissions per module, bundled into staff roles shipped as editable data (executive, membership, accounting, education, read-only). Field-level rights: a policy on catalogue fields says per role or actor (staff, the member, a broker, an API client, the sync) whether a field is seen, edited or edited only by sync; forms, pages, portal, lists, reports, exports and API all read it; the REALTOR® layer registers the M1 access codes as policy entries (D-0084); sensitive fields are a field rule (D-0101). Record-level scopes (people related to my organization and branches, members of my group, my own records) are registered query filters applied in the database. Layers register permissions, field policies and scopes through extension points.
- **Reason:** Owner accepted the proposed answer to 9.13, session 9, 2026-11-27 ([`plan/11-operations.md`](plan/11-operations.md)).

## D-0107: API clients

- **Decision:** API client tokens created by staff with a permission, shown once and stored hashed, scoped (read or write per resource, or read-only to named published reports), with optional expiry, revocable, each with its own rate limit, every call logged. A client acts as a named API client with its own field policy and scopes, never as a staff user (published reports still run with their publisher's permissions, D-0081). OAuth client credentials through django-oauth-toolkit when a partner needs them, with the same scopes.
- **Reason:** Owner accepted the proposed answer to 9.14, session 9, 2026-11-27 ([`plan/11-operations.md`](plan/11-operations.md)).

## D-0108: Retention defaults

- **Decision:** Defaults, all settings: change history forever; message bodies 2 years (the message record stays); report runs the last 20 or 90 days, whichever keeps more; API call and M1 exchange logs 1 year; login and access logs 1 year; finished jobs 30 days, failed jobs 1 year. A nightly job prunes and logs what it pruned.
- **Reason:** Owner accepted the proposed answer to 9.15, session 9, 2026-11-27 ([`plan/11-operations.md`](plan/11-operations.md)).

## D-0109: Communication history

- **Decision:** Staff with the people view permission see message records (subject, time, status, opens where reported) on the member page; message bodies need the communications permission. Members see the messages sent to them in the portal.
- **Reason:** Owner accepted the proposed answer to 9.16, session 9, 2026-11-27 ([`plan/11-operations.md`](plan/11-operations.md)).

## D-0110: Footprint

- **Decision:** The per-install footprint estimate from session 2 is measured on the skeleton together with the load test (D-0104); session 10 schedules it. The hosted option's sizing comes from the measurement.
- **Reason:** Owner accepted the proposed answer to 9.17, session 9, 2026-11-27 ([`plan/11-operations.md`](plan/11-operations.md)).

## D-0111: Milestones and their order

- **Decision:** Milestones in this order, with no calendar dates: v0.1 skeleton (scaffold, CI, permission service, reporting catalogue base, jobs, minimal notifications, change history, people, organizations, groups, merge, import, staff-shell prototype, logins with staff MFA, portal profile, security baseline, demo data, Compose deployment, backups, observability, signed image, load test and footprint); v0.2 memberships, requirements and reporting (saved lists, builder, JSON, published reports, work queue, first API); v0.3 money, started only when the accountant's review is in; v0.4 events and communications; v0.5 the REALTOR® layer; v1.0 renewal-cycle ready on Django 6.2 LTS. If the accountant is late when v0.2 ends, the layer's work that needs no money goes next.
- **Reason:** Owner accepted the proposed answer to 10.1 and 10.2, session 10, 2026-11-27 ([`plan/12-roadmap.md`](plan/12-roadmap.md)).
- **Status:** accepted; the order after v0.2 superseded in part by D-0178 (website and directory inserted as v0.3).

## D-0112: Issues

- **Decision:** One GitHub milestone and one tracker issue per release. The v0.1 child issues are written now; later milestones keep a checklist in their tracker and get child issues when they start. Each child issue names the decisions it carries out.
- **Reason:** Owner accepted the proposed answer to 10.3, session 10, 2026-11-27 ([`plan/12-roadmap.md`](plan/12-roadmap.md)).

## D-0113: Definition of done

- **Decision:** A feature is done when check.sh passes locally and in CI; it has tests (Playwright for key journeys); its docs and the demo data generator are updated; migrations follow D-0098; catalogue fields, permissions, field policy and scopes are registered; strings are marked for translation; portal and website pages pass axe; no personal data in logs, metrics or errors; the release notes have a line.
- **Reason:** Owner accepted the proposed answer to 10.4, session 10, 2026-11-27 ([`plan/12-roadmap.md`](plan/12-roadmap.md)).

## D-0114: Pilot

- **Decision:** Look for a pilot association once v0.3 starts, so the pilot can run a renewal cycle on v1.0.
- **Reason:** Owner accepted the proposed answer to 10.5, session 10, 2026-11-27 ([`plan/12-roadmap.md`](plan/12-roadmap.md)).

## D-0115: Going public

- **Decision:** The repository goes public at the v0.1 release (D-0013), once the owner's trademark search and NAR legal's answer about the marks are in; otherwise it stays private until they are.
- **Reason:** Owner accepted the proposed answer to 10.6, session 10, 2026-11-27 ([`plan/12-roadmap.md`](plan/12-roadmap.md)).

## D-0116: License headers

- **Decision:** Every source file carries `SPDX-License-Identifier: AGPL-3.0-or-later`, enforced by `reuse lint` in check.sh. Layers in this repository are AGPL too.
- **Reason:** Owner accepted the proposed answer to 10.7, session 10, 2026-11-27 ([`plan/12-roadmap.md`](plan/12-roadmap.md)).

## D-0117: DCO check

- **Decision:** A GitHub Actions job fails a pull request if any commit lacks a Signed-off-by line; no third-party app.
- **Reason:** Owner accepted the proposed answer to 10.8, session 10, 2026-11-27 ([`plan/12-roadmap.md`](plan/12-roadmap.md)).

## D-0118: M1 mock repository

- **Decision:** The upgraded mock M1 server (from frankenmock's mock1_server, D-0082) lives in its own private repository `m1-mock` under the MIT license. NAR's M1 Developers Guide stays out of it (in mock_one). It goes public only once it holds nothing from NAR.
- **Reason:** Owner accepted the proposed answer to 10.9, session 10, 2026-11-27 ([`plan/12-roadmap.md`](plan/12-roadmap.md)).

## D-0119: Order of REALTOR® layer work

- **Decision:** The layer is built in this order: the mock and file adapter; mapping and import with access codes as field policy; COE and Fair Housing rules; offices, DR role and certification; dues products (needs v0.3); RPAC and Find a REALTOR®; eCommerce and the real M1 API adapter when access exists.
- **Reason:** Owner accepted the proposed answer to 10.10, session 10, 2026-11-27 ([`plan/12-roadmap.md`](plan/12-roadmap.md)).

## D-0120: Staff-shell prototype

- **Decision:** Early in v0.1, right after the people models: a dense member page, a 10,000-member list and a mocked bill-run screen decide between Wagtail admin and our own staff UI before more screens are built. The result is recorded as a decision.
- **Reason:** Owner accepted the proposed answer to 10.11, session 10, 2026-11-27 ([`plan/12-roadmap.md`](plan/12-roadmap.md)).

## D-0121: Reporting in the first releases

- **Decision:** v0.2 ships the catalogue, saved lists and the builder with list and summary reports, JSON output and published reports. Cross-tabs, charts and scheduling come after v1.0 at the earliest.
- **Reason:** Owner accepted the proposed answer to 10.12, session 10, 2026-11-27 ([`plan/12-roadmap.md`](plan/12-roadmap.md)).

## D-0122: Later features

- **Decision:** Event guests, self check-in, recurring events, tracks, live Zoom/Teams, instructor pay; SMS; ethics cases; the OIDC provider and SAML; OAuth client credentials; the hosted-option kit; report cross-tabs, charts and scheduling; state licence, MLS and lockbox adapters; household memberships: none is in the releases up to v1.0; each is built when a pilot or a layer asks for it.
- **Reason:** Owner accepted the proposed answer to 10.13, session 10, 2026-11-27 ([`plan/12-roadmap.md`](plan/12-roadmap.md)).

## D-0123: Versioning

- **Decision:** Releases are 0.x until v1.0, which ships on Django 6.2 LTS (D-0015).
- **Reason:** Owner accepted the proposed answer to 10.14, session 10, 2026-11-27 ([`plan/12-roadmap.md`](plan/12-roadmap.md)).

## D-0124: Licence data for files without headers

- **Decision:** `REUSE.toml` gives every file the copyright line "The open-ams contributors" (no per-person copyright;
  contributors keep theirs under the DCO). Markdown docs and config files that take no header are AGPL-3.0-or-later.
  The source material (`M1_Schema_Complete.md`, `m1_schema.json`, `crm_research.pdf`) is marked
  `LicenseRef-source-material`: kept as given, rights with its authors, no licence granted by this project. Whether
  the source material may stay in the repository once it is public is part of the going-public check (D-0115).
- **Reason:** `reuse lint` (D-0116) needs copyright and licence data for every file. Made while building #11,
  2026-11-27; open for the owner to overrule.
- **Status:** accepted by the owner, 2026-11-27, except the source-material part, which is superseded by D-0127.

## D-0125: One distribution, environment settings

- **Decision:** `open_ams` and `open_ams_realtor` are built from one `pyproject.toml` into one distribution,
  `open-ams`; the layer is turned on by `OPEN_AMS_LAYERS` (its `INSTALLED_APPS` entry). The layer gets its own
  distribution when it needs its own release cycle or another layer appears (D-0016). Settings are read from
  environment variables only (`DATABASE_URL` via dj-database-url; no settings files per site, no `.env` loader).
- **Reason:** The lightest layout that keeps the import rule checkable (import-linter) and one image (D-0023).
  Made while building #11, 2026-11-27; open for the owner to overrule.
- **Status:** accepted by the owner, 2026-11-27.

## D-0126: CI tools

- **Decision:** Dependency updates by Dependabot (built into GitHub, no app to install; weekly, minor and patch
  grouped) rather than Renovate. Secret scan by gitleaks run from its pinned container image over the whole history,
  not the gitleaks Action. pip-audit on the packages exported from `uv.lock`. The audit and the secret scan run in CI
  only, not in `tools/check.sh`, so the local gate needs no network. The DCO check skips merge commits and pull
  requests opened by Dependabot, which cannot sign off. Image scanning waits for the image (signed image issue, D-0103).
- **Reason:** The lightest tools that cover D-0100 and D-0117 without a third-party app. Made while building #12,
  2026-11-27; open for the owner to overrule.
- **Status:** accepted by the owner, 2026-11-27.

## D-0127: Source material out of the repository

- **Decision:** Supersedes the source-material part of D-0124. `M1_Schema_Complete.md`, `m1_schema.json` and
  `crm_research.pdf` leave this repository and live in the owner's private `jeremeybingham/docs` repository, folder
  `open-ams/`, kept as given. `LicenseRef-source-material` and its `REUSE.toml` entry go with them. Notes about the
  material stay in `docs/` (for example `plan/01-research-summary.md`). The files remain in this repository's git
  history; removing them from history (a rewrite and force-push) is done at the going-public check (D-0115), with
  the owner's go-ahead at that time.
- **Reason:** Owner's choice when reviewing D-0124, 2026-11-27: third-party material with no licence to grant does
  not belong in a repository that will go public.

## D-0128: Job wrapper details

- **Decision:** `open_ams.jobs` offers `@task` (`.defer()`, `.defer_at()`, still callable inline), `@schedule(cron)`
  for functions with no arguments, `failed_jobs()`, `stuck_jobs()` and `register_pruner()`. The worker is
  `manage.py worker` (`--queues`, `--concurrency`, `--one-shot`). Schedules run in the association's time zone, a new
  setting `OPEN_AMS_TIME_ZONE` (default UTC; D-0021 names it); a run missed while no worker was up is skipped, not caught
  up, and each schedule holds a lock so two runs never overlap. The nightly pruning job runs at 02:30 and calls each
  module's pruner; cancelled and aborted jobs count as finished (30 days), failed jobs are kept a year (D-0108); a
  failing pruner does not stop the others, but the job then fails so it shows in the work queue. A job is stuck when
  it is running on a worker that sent no heartbeat for 5 minutes, or has been due for an hour with no worker taking it.
  Job arguments are not shown in these lists (D-0099). Retention days are `OPEN_AMS_RETENTION_FINISHED_JOBS_DAYS` and
  `OPEN_AMS_RETENTION_FAILED_JOBS_DAYS`.
- **Reason:** Details #13 left open, settled while building it, 2026-11-27; open for the owner to overrule. Skipping
  missed runs is Procrastinate's behaviour and suits nightly housekeeping; the thresholds keep a normal backlog (a bill
  run queuing thousands of jobs) from looking stuck while still catching a worker that is down.
- **Status:** accepted by the owner, 2026-11-27.

## D-0129: Required CI checks on main

- **Decision:** Branch protection on `main` requires the four CI checks (`check.sh`, `DCO sign-off`, `pip-audit`,
  `secret scan`), each pinned to GitHub Actions so no other app can report them. The branch need not be up to date
  with `main` before merging; no review is required (one maintainer); admins can bypass in an emergency. Dependabot
  PRs pass the DCO check because the job is skipped for them, and a skipped job counts as passed.
- **Reason:** Owner's choice, 2026-11-27, the open question left by D-0126. Set through the GitHub API.

## D-0130: Change history details

- **Decision:** `open_ams.history` is the only module that imports django-pghistory (import-linter checks it, migrations
  excepted). `@track()` records inserts, updates and deletes with the request's user id and path
  (pghistory's middleware); `context()` adds labels such as `source="import"`; `events_for(obj)` lists a record's
  changes. Django's accounts (`auth.User`, its group and permission links) are tracked through proxy models in
  `open_ams.history`, so the trigger migrations are ours and not Django's; the password hash and `last_login` are left
  out. The history tables are not made append-only, because anonymising a person (D-0101) must be able to scrub old
  values from their history; that scrubbing is built with the people module. Wagtail 7.4 LTS is installed now (core
  apps only: `wagtail`, `taggit`, `modelcluster`; no admin URLs until #22) so admin actions go to its audit log
  through `log_action()`; its entries are kept forever, like the change history. Logins, logouts and failed logins are
  recorded in `LoginRecord` from Django's login signals: the user (on a failed login only when the name given matches an
  account; the name typed is never stored), the IP address (`REMOTE_ADDR`, until the deployment work trusts a proxy
  header) and the browser string. `record_access()` writes `AccessRecord` (who, action, record or named target) for
  views and exports that need an audit trail. Both kinds of record refuse updates (a trigger) and are pruned nightly
  after `OPEN_AMS_RETENTION_ACCESS_RECORDS_DAYS` (default 365, D-0108).
- **Reason:** Details #14 left open, settled while building it, 2026-11-27; open for the owner to overrule. Proxy models
  are pghistory's documented way to track another package's models. One setting covers login and access logs because
  D-0108 gives them one period.
- **Status:** accepted by the owner, 2026-11-27.

## D-0131: Catalogue base

- **Decision:** `open_ams.reporting` holds the catalogue as a registry built in code at start-up; it has no tables,
  because what can be reported on is defined by the code that ships. Each app (core module or layer) declares its
  sources in a `catalogue.py` module, imported at start-up like `admin.py`; a layer adds fields and relations to a core
  source with `extend()` (D-0025). Source, field and relation keys are lower-case letters, digits and underscores; a
  field path follows relations with dots (`person.office.name`). A renamed field or relation lists its old keys in
  `former_keys` and old paths keep resolving, which is the hook the deprecation policy and the rewrite of saved
  definitions (v0.2) build on. A field's type, label and choices come from the model field unless declared; money is
  declared as `money`. A computed field is a function of the lookup prefix returning an ORM expression, so it works
  through relations as well as on its own source. Every field is personal data unless declared `personal=False`
  (the safe default for D-0081's secret URLs); a `sensitive` field (D-0101) is always personal. Sources and fields
  name the permission they need as a string; `resolve()` collects every permission on a path, and the permission
  service (#16) decides what they mean, including the sensitive-data permission. Registrations are checked against
  the models by a Django system check (`reporting.E001`, so `manage.py check` and the tests fail on a broken one),
  and `checks.check_field` runs each registered field through a filter, a grouping, a sum and an export: the
  generated per-field test of D-0070. Whether an association has turned a sensitive field on is left to the module
  that stores it (#17).
- **Reason:** Details #15 left open, settled while building it, 2026-11-27; open for the owner to overrule. A code
  registry keeps field keys under review in pull requests, where the deprecation policy can be enforced; personal by
  default means a forgotten flag hides data rather than publishing it.
- **Status:** accepted by the owner, 2026-11-27.

## D-0132: Permission service details

- **Decision:** `open_ams.permissions` is the one permission service; checks take a subject built for an actor
  (`staff(user)`, `member(user)`, `broker(user)`, `api_client(...)`, the sync).
  - **Actions and roles:** action permissions are Django permissions (`app_label.codename`), declared by each module
    on its models (`Meta.permissions`). A staff role is a Django group, so roles stay editable data and Wagtail's
    admin, if chosen in #22, uses the same ones; a `Role` row beside the group holds its record scopes, a
    description and the starter key, and is tracked in the change history, as are groups and their permission links.
    The five starter roles (executive, membership, accounting, education, read-only) are registered in code, and
    each module and layer adds its permissions to them with `grant()` in its `access.py`. After each `migrate` a
    starter role not installed before is created (adopting a group of the same name), and a permission granted
    since the last run is added once; a role the association deleted is not recreated, and a permission it took
    away is not added back (`StarterRoleInstall` remembers both). Members and brokers hold no action permissions;
    they act through views that apply scopes and the field policy. The sync has every action permission; the field
    policy limits what it changes.
  - **Field policy:** `FieldRule`s are registered in code next to the catalogue (D-0131), one per field; a layer may
    replace a core rule (`replace=True`), which is how the M1 access codes (D-0084) override the default. A rule lists
    the actors that see the field and those that edit it (`sync_only()` for edited by the sync only). A field with no
    rule is seen and edited by staff and the sync, and by nobody else. Staff and API clients also need the
    permissions the catalogue names on the path to see it, and the model's change permission (or the rule's
    `edit_permission`) to edit it. Computed fields, and fields reached through a relation, are view-only. Per-role
    field rules as data were not built: roles reach fields through permissions.
  - **Sensitive fields (D-0101):** off for everyone until the module that stores the association's choice registers
    a switch (`register_sensitive_switch`, #17); then staff, brokers and API clients need
    `permissions.view_sensitive`; the member sees their own, and the sync moves them, without it.
  - **Record scopes:** `Scope`s are registered query filters on a catalogue source. Members and brokers get the scopes
    registered for their actor, and no rows when there is none. A staff user sees every row of a source unless each
    of their roles carries a scope on it; then the rows of any of those scopes (roles add up). A role naming a scope
    that is no longer registered (a layer turned off) sees nothing, so a missing layer never widens access. API
    clients see the scopes their token names, or every row. Superusers and the sync see every row.
  - A system check (`permissions.E001`) fails on an unknown permission named by a catalogue source or field, a field
    rule or a starter-role grant, and on rules or scopes that do not fit the catalogue.
- **Reason:** Details #16 left open, settled while building it, 2026-11-27; open for the owner to overrule. Django's
  groups and permissions are the standard tools and avoid a second role system; registering rules in code keeps
  them under review like catalogue keys; every default errs on hiding data (no rule: staff only; sensitive: off;
  unknown scope: nothing).
- **Status:** accepted by the owner, 2026-11-27.

## D-0133: People module details

- **Decision:** How #17 carries out D-0026, D-0027 and D-0033.
  - **Platform app:** code lists, custom fields and the sensitive-field switch live in a new platform app
    `open_ams.core` (the "core" of `05` section 3.1), below people and above permissions in the import-linter layers.
  - **Code lists:** an abstract `CodeList` (code, label, order, active; the code is unique and fixed, entries are
    retired, not deleted). Contact types are one list with a `kind` (email, phone, address), code unique per kind.
    Starter entries (roles: employee, owner, principal, office manager, contact; contact types: home, business,
    mobile, mailing, fax, other) are added by a data migration, labelled in `LANGUAGE_CODE`. Organization kind is a
    Python enum, because federation logic uses it.
  - **Person:** text fields have no length limit (PostgreSQL `varchar` without a limit). A name needs a given or a
    family name. The member number is optional and unique when set; how numbers are assigned is left to memberships
    (v0.2) and import (#20). The login link is `Person.account`, a nullable one-to-one to Django's user, set null if the
    account is deleted. Birth date is the only sensitive field for now.
  - **Contact points:** "one preferred per owner and type group" (`05` section 3.4) is read as one preferred row per
    owner and contact type (so a person may have a preferred home and a preferred business email); which address a
    message goes to is for `open_ams.notifications` (#23). Opt-outs: `no_mail` on addresses, `no_calls` and `no_texts`
    on phones; email opt-outs are subscription topics (D-0066). Addresses are free lines plus locality, region, postal
    code and an ISO country code. Deleting a person or organization deletes its contact points and relationships
    (persons are normally anonymised, D-0101, not deleted); a relationship role or contact type in use cannot be
    deleted; an organization with branches cannot be deleted.
  - **Relationships:** one current (no end date) primary relationship per person, by a partial unique index.
  - **Custom fields:** definitions name the record kind by content type; values are validated in `full_clean()`
    (forms, import and API call it); unknown keys are refused, inactive definitions keep their values unchecked;
    numbers are stored as JSON numbers (never money). Who sees and edits a custom field is stored on the definition
    as actor lists and checked through the permission service (`rule_access`). Custom fields are not catalogue fields
    yet: reporting on them comes with the report builder (v0.2). Expression indexes for searchable fields are not
    built yet.
  - **Sensitive switch:** a `SensitiveField` row (source, field) turns one sensitive catalogue field on; staff with
    `core.add_sensitivefield` (the executive role) manage them. Checked with one small query per field check.
  - **Access:** members see their own record, relationships, related organizations and contact points (the
    `own_*` scopes, which match nothing without a signed-in user); they edit their preferred name, birth date and
    contact points; legal names and the member number are changed by staff or the sync. The core registers nothing
    for brokers: which roles make a broker is the REALTOR® layer's business. Grants: executive and membership manage
    the records (executive also the code lists, custom field definitions and sensitive switches; membership may
    rename code-list entries); accounting, education and read-only view them.
- **Reason:** Details #17 left open, settled while building it, 2026-11-27; open for the owner to overrule. Each
  default keeps to the plan's text where it is clear and hides data where it is not.
- **Status:** accepted by the owner, 2026-11-27.

## D-0134: Groups and federation details

- **Decision:** How #18 carries out D-0028 and the federation part of D-0029.
  - **Groups:** `open_ams.groups`, above people. A group has a name, a type (code list; starter entries board,
    committee, task force, chapter, interest group), an optional parent group (no cycles), a description, optional
    start and end dates (the end date is when it was dissolved) and a visibility: staff only (the default), members or
    public. Groups take custom fields. A group type, position or parent group in use cannot be deleted.
  - **Terms:** a group membership is one term: a group, a person, a position (code list; starter entries chair, vice
    chair, secretary, treasurer, member, staff liaison) and optional start and end dates (an open date means "no limit
    on that side"). A person may hold several positions in a group at once, but not the same position in the same
    group over overlapping days: a PostgreSQL exclusion constraint (needs the `btree_gist` extension, created by the
    migration) plus the same check in `full_clean()`. Back-to-back terms are allowed. Deleting a person or a group
    deletes their terms. `current(on)` lists the groups and terms in force on a day (default: today in the
    association's time zone).
  - **Access:** members see groups whose visibility is "members" or "public" and the groups they serve in, and only
    their own terms; rosters (other members' terms) wait for the portal (#25). Visibility itself is staff-only. Grants
    as for people: executive and membership manage groups and terms (executive also the code lists; membership may
    rename entries); accounting, education and read-only view them. Catalogue sources `groups` and
    `group_memberships`; the people source gets a `group_memberships` relation from the groups module.
  - **Federation:** `OPEN_AMS_ASSOCIATION` holds the UUID of the organization that is this install; it is unset until
    that record exists. `open_ams.people.federation.this_association()` reads it and raises `ImproperlyConfigured` if it
    names no organization or one that is not an association; `federation(org)` gives the chain up through the parents.
    An association's parent must be an association (checked in `full_clean()`); other kinds are not restricted.
- **Reason:** Details #18 left open, settled while building it, 2026-11-27; open for the owner to overrule. Each
  default keeps to the plan's text where it is clear and hides data where it is not.
- **Status:** accepted by the owner, 2026-11-27; whether `btree_gist` can be created by a database owner who is not
  a superuser is checked in the deployment work.

## D-0135: Duplicates and merge details

- **Decision:** How #19 carries out D-0030.
  - **Scope:** people only. Organizations are not matched or merged yet; that comes when a module needs it (the
    REALTOR® layer's offices are the likely first).
  - **Rules:** `name` (trigram similarity of given and family name, `pg_trgm` with a GIN index; at or above
    `OPEN_AMS_DUPLICATE_NAME_SIMILARITY`, default 0.6), `email` (the same address, any case) and `phone` (the same
    digits, at least seven). `OPEN_AMS_DUPLICATE_RULES` picks the rules (default all three). The member number is
    unique, so it cannot match; licence and other outside numbers are matched by the module that holds them, which
    records what it finds with `flag_pairs`. A job runs the rules over everyone every night at 03:00 (association
    time); `find_duplicates_of(person_id)` checks one person, for imports and new records.
  - **Pairs:** a found pair is stored once (lower key first) with its reasons and the name similarity; a later run
    adds new reasons to an open pair. Staff merge it or dismiss it ("not duplicates"); a dismissed pair is never
    flagged again. Pairs are not in the change history; the pair keeps who dismissed it and when.
  - **Values:** staff name the survivor and the fields to take from the merged person (`take`, including
    `custom.<key>`); everything else keeps the survivor's value, except that a field empty on the survivor, or a
    custom field only the merged person has, is filled from the merged person so nothing is lost silently. The merge
    record lists every value taken.
  - **Records:** every row that points to the merged person moves to the survivor, found by walking the model's
    relations, so rows of later modules and of layers move without code of their own (history tables excepted). The
    merged person's preferred contact points and current primary relationship lose their flag when the survivor
    already has one. A login moves when the survivor has none; when both have one the merge is refused, as it is when
    both have a row of any other one-to-one record. A module whose rows cannot simply move listens to
    `person_merging` and refuses the merge (`ValidationError`) or fixes them: the groups module refuses when both
    people hold the same position in the same group on overlapping days.
  - **Afterwards:** the merged person is deleted; a `PersonMerge` row keeps the survivor, the merged UUID and key,
    the values taken, who and when. `resolve_person(uuid)` follows a merged UUID to the survivor; when a survivor is
    merged in turn its merge rows move too, so a redirect is always one step. `history_of(person)` reads the
    survivor's history with that of everyone merged into it; the merge's own changes carry `merge_into`,
    `merge_from` and `merged_by` (keys only) in their history context. `person_merged` is sent inside the
    transaction, so a layer queues its outside report as a job that commits with the merge.
  - **Access:** `people.merge_person`; executive and membership merge, view and dismiss pairs and view merges;
    accounting, education and read-only view pairs and merges. Catalogue sources `duplicate_pairs` and
    `person_merges`. The checks go through the permission service.
- **Reason:** Details #19 left open, settled while building it, 2026-11-27; open for the owner to overrule. Each
  default keeps to the plan's text where it is clear and refuses rather than guesses where data could be lost.
- **Status:** accepted by the owner, 2026-11-27.

## D-0136: Import framework details

- **Decision:** How #20 carries out D-0032.
  - **Base:** our own code on Python's `csv` and openpyxl (with defusedxml, so a workbook cannot expand XML
    entities), not django-import-export. Its resources are classes written per model, while our mappings are data
    staff choose per file; one of our rows writes several tables (a person and their contact points); every field
    must be checked through our permission service (D-0106); and its background runs assume Celery while ours go
    through `open_ams.jobs` (D-0019). What it would have given us (reading files, a dry run) is a small part of the
    work.
  - **Where:** a platform app `open_ams.imports` (beside `core` in the module stack). A module or a layer registers an
    `Importer` (its fields, the keys rows can be matched on, the permission check of a mapping, how one row is
    written) and ready-made `Mapping`s in its `imports.py`. The people module registers the first importer.
  - **Files:** CSV in UTF-8 (comma, semicolon or tab, found by sniffing) or `.xlsx` (first sheet); the first row
    holds unique column names. Every cell is read as text; Excel dates become `YYYY-MM-DD`, whole numbers lose `.0`.
    Other encodings are refused with a message to save as CSV UTF-8.
  - **Steps:** upload keeps the rows in the database (`ImportRun`, `ImportRow`). The mapping is file column → field
    key, plus the match key; it can be suggested from column names, saved by name (`ImportMapping`, in the change
    history) or taken from a registered one. A changed mapping needs a new test run; the import needs a test run of
    the current mapping. The test run applies every row inside one transaction and rolls it back, so later rows see
    earlier ones (a file that lists someone twice tests as create then update). The import runs rows in chunks of
    500, each row on its own savepoint: a bad row is an error in the report and the others go in; a failed import
    starts again where it stopped. One import job runs at a time. Both jobs act as the staff member who queued them
    and check their permissions again when they run.
  - **Report:** CSV of the file's columns plus outcome (create, update, unchanged, error), messages, the record's
    UUID and the duplicates flagged; cells that would start a spreadsheet formula get a leading `'`. Database errors
    are reported by type only (their text can quote values, D-0099). Downloading it is an access record.
  - **People importer:** matches on the UUID (a merged person's UUID finds the survivor; an unknown UUID is an error),
    the member number, an email address or a text custom field; a blank match value creates a person; two people
    matching is an error. A blank cell never clears a stored value. One email address, phone and address per row,
    added when the person does not have it (email any case, phone by digits, address by first line and postal
    code), typed by a `*_type` code or the first active type, preferred when the person has no preferred one of that
    type. A created or changed person goes through the duplicate rules (D-0135) and new pairs are flagged, never
    merged. Mapping a field needs the right to edit it (the birth date stays out until the association turns it on).
  - **Access:** `imports.add_importrun` to upload and run, `imports.view_importrun` to read runs and download
    reports, the mapping permissions to save mappings; executive and membership hold them all, accounting, education
    and read-only view. The importer's own records' permissions apply as well. Catalogue source `import_runs` (counts
    and dates, no rows).
  - **Retention:** the rows copy the file's personal data, so they are deleted
    `OPEN_AMS_RETENTION_IMPORT_ROWS_DAYS` (default 90) after the import finishes, or after the upload if it never
    ran; the run and its counts stay, and the changes stay in the change history (D-0108).
  - **Until the staff screens exist:** `manage.py import_file` runs the steps from the command line as a named
    staff user.
- **Reason:** Details D-0032 left open, settled while building #20, 2026-11-27; open for the owner to overrule.
- **Status:** accepted by the owner, 2026-11-27.

## D-0137: Demo data generator details

- **Decision:** How #21 carries out the demo data part of D-0103 and D-0113.
  - **Where:** a platform app `open_ams.demo` (beside `core` and `imports` in the module stack) with the command
    `manage.py demo_data --members N --seed S [--files DIR]` (default 1,000 members, seed 1). Each module or layer
    adds its records in its `demo.py` with `@register(key, fills=[models])`; steps run in `INSTALLED_APPS` order
    (layers last) and pass what they made to later steps in `demo.made`. Every step runs in one transaction.
  - **Empty databases only:** the command refuses when any model a step fills has rows. It never adds to or clears
    real data, so it cannot be pointed at a live install by mistake.
  - **Invented values, no new dependency:** names come from built-in lists (family names joined from two parts, such
    as Ash + ford, so 10,000 people have few exact repeats), not Faker. Email addresses use the reserved
    `example.com`/`.org`/`.net` domains (RFC 2606). Phone numbers are in the fictional `555-0100`–`555-0199` range,
    unique up to 79,900 numbers. Addresses are in invented towns of an "Example State". The formats are US-style:
    there is no country setting yet, and demo data is not user-facing text.
  - **Same seed, same data:** apart from UUIDs and timestamps.
  - **What people and groups add:** the federation (national, state, local; the local one's UUID is printed for
    `OPEN_AMS_ASSOCIATION`); firms, a quarter of them with branch offices; members with member numbers, plus a tenth
    more people without; contact points, birth dates and a "Practice area" custom field; employee, owner, office-
    manager and past relationships; one person in 100 entered a second time (short or misspelled name, same email in
    other case or same phone); the nightly duplicate scan's pairs, one merged and one dismissed; a board with yearly
    officer terms over three years, six committees and a subcommittee, chapters (one per 1,500 members), two
    interest groups with open-ended terms, and a dissolved task force.
  - **Acting staff:** a `demo-staff` user in the executive starter role, without a usable password, does the merge
    and dismissal and is the user for `import_file` on the example file.
  - **Example file:** `--files DIR` writes `people.csv` for `import_file people people.csv --user demo-staff
    --suggest --match-on member_number`: five updates, five new people, one like someone already there (flagged),
    one bad email address (an error).
  - **Speed:** 10,000 members (11,100 people, 1,700 flagged pairs) build in about 25 s on the development machine.
    Before the duplicate scan the step refreshes the table statistics and merges the trigram index's pending list,
    which a vacuum would do for committed rows; without that the scan alone took 80 s.
  - **Covered by a test:** every model of our apps must have demo rows after a build, or be on the test's list of
    models the demo leaves empty, with the reason (D-0113).
- **Reason:** Details #21 left open, settled while building it, 2026-11-27; open for the owner to overrule.
- **Status:** accepted by the owner, 2026-11-27.

## D-0138: Staff shell: Wagtail admin

- **Decision:** The prototype for #22 answers D-0120 in favour of D-0017's plan: **the Wagtail admin is the staff
  shell**. We do not build our own staff UI.
  - **What was built:** inside the admin at `/admin/`:
    - a member list using Wagtail's `BaseListingView`, with sortable columns, live search, a filter and paging;
    - a dense member page with a summary, tabs, contacts, relationships, custom fields, panels from other modules
      and history;
    - a mocked bill run (`open_ams.billing`, superusers only) with a start form, a draft review of every invoice,
      a confirm step and an htmx progress screen.

    Every screen reads through the permission service:
    - the list and the page apply record scopes;
    - columns, search fields, page fields and history values show only what the field policy lets the user see;
    - opening a member page writes an access record (D-0100).
  - **Measured:** on the demo database built with `demo_data --members 10000` (11,100 people), median times with
    Django's test client on the development machine:

    | Screen | Time | Queries |
    |---|---|---|
    | List page 1 | 37 ms | 13 |
    | List page 100 | 52 ms | 13 |
    | Sorted by member number | 32 ms | 13 |
    | Name search | 26 ms | 10 |
    | Member number search | 12 ms | 10 |
    | Member page | 37 ms | 33 |
    | Bill-run draft (totals and the first 50 of 10,000 invoices) | 48 ms | 9 |
    | Bill-run draft, page 150 | 73 ms | 9 |

    The name search uses the trigram index. Nothing came near the limits of the admin: its table, filter, tab and
    panel pieces covered every screen without forking a Wagtail template.
  - **How our screens fit in:**
    - each module adds its own Django views under the admin with the `register_admin_urls` hook and a menu item
      that shows only when the user holds the view permission;
    - the views use Wagtail's base views and template tags;
    - our own CSS stays small and uses Wagtail's colour variables.
  - **Member page extension point:** a module or layer adds a panel or a whole tab by calling
    `open_ams.people.staff.register_member_panel` from its `AppConfig.ready` (D-0025). The panel's context function
    returns `None` to leave the panel out. Groups adds its terms panel this way.
  - **What the admin needs:**
    - `wagtail.users`, `wagtail.documents`, `wagtail.images` and `wagtail.search` are installed: the admin's
      templates refer to them;
    - the starter roles hold `wagtailadmin.access_admin`;
    - `OPEN_AMS_BASE_URL` sets `WAGTAILADMIN_BASE_URL`, the URL used in links in the admin's emails.
  - **htmx beside Stimulus:** Wagtail drives its own widgets with Stimulus controllers. htmx 2 is vendored (0BSD),
    loaded only on the screens that use it, and the two do not interfere. Alpine.js is not needed yet.
  - **Lists annotate only the page shown:** the list's computed columns (preferred email, organization) run as a
    second query for the 50 rows on the page. Annotating the whole queryset made deep pages slow (107 ms on page
    100), because the database computed them for every row the offset skipped.
  - **Left for later:**
    - every `scoped()` call reads the user's roles again (about a third of the member page's 33 queries); the
      permission service can cache them for the request;
    - the bill-run draft pages with OFFSET.
- **Reason:** #22, 2026-11-27. The prototype met D-0120's test, so D-0017 stands. The details above were settled
  while building it and are open for the owner to overrule.
- **Status:** accepted by the owner, 2026-11-27.

## D-0139: Minimal notifications details

- **Decision:** How #23 builds the v0.1 part of D-0062. The details were settled while building it.
  - **Place in the module stack:** `open_ams.notifications` sits **just above people** and below groups, not with
    the platform apps below people as `08-events-and-communications.md` drew it. A message record points at the
    Person and EmailAddress it went to (for the member page's communication history and the merge), and the bounce
    handling of D-0063 will mark an EmailAddress undeliverable, so the module needs people. Every module that sends
    (groups, memberships, billing, events) is above it, so it is still below every sender.
  - **Message kinds:** each module registers its kinds in its `notifications.py`: a key (`module.name`, stored on
    every record, never renamed), a label, a **topic key** and the merge fields. `send()` refuses merge data with
    missing or extra fields. The topic is stored as text until the topic model of D-0066 (v0.4) exists; no opt-out is
    checked yet, because there are none to check.
  - **Recipients:** a Person (their preferred email address), an EmailAddress, or a plain address for someone with no
    person record (a login code to a new account). The address used is copied onto the record.
  - **Templates:** the default templates ship as files in `templates/notifications/<kind>/` (`subject.txt`,
    `body.txt`, optional `body.html`); a system check fails on a missing one. Text parts render without HTML
    escaping. Staff-edited templates and the restricted engine (D-0064) come in v0.4; the version stored is 1.
  - **Rendering on send:** the direct backend's messages are rendered when `send()` creates the record (merge data
    first goes through JSON, so the stored data renders the same), so a template error shows at once and the record
    has its subject straight away. The job only hands it off.
  - **Once only:** the delivery job claims the record (queued to a new status, `sending`) and commits before it
    sends. A retried or duplicated job finds it claimed and does nothing. A message whose worker died while sending
    stays `sending` for staff; it is never re-sent by itself.
  - **Failures:** a backend error sets `failed` with the error's class name only (no text, which can quote the
    address; D-0099). No automatic retry: a failed SMTP send may still have been delivered. Resending is a staff
    action, which comes with the communication screens.
  - **Secret kinds:** a kind marked `secret` (login codes, password resets) has its merge data and bodies cleared as
    soon as it is handed off or fails; the subject stays.
  - **Who sees what (9.16):** the record needs `notifications.view_message` (all starter roles); bodies need
    `notifications.view_message_body` (executive and membership).
  - **Retention:** bodies and merge data are cleared after `OPEN_AMS_RETENTION_MESSAGE_BODIES_DAYS` (default 730,
    the two years of 9.15); the record stays.
  - **Email settings:** `EMAIL_BACKEND` (`smtp`, `console`, an anymail provider name such as `postmark`, or a dotted
    path), the SMTP variables and `ANYMAIL_*` variables fill Django 6.1's `MAILERS` setting (the `EMAIL_*` settings
    are deprecated in 6.1). So **Django 6.1 is the minimum** (it was already the locked version). django-anymail is a
    dependency, so a provider needs no extra install. `OPEN_AMS_FROM_EMAIL` is the sender; `check --deploy` warns
    while it is unset.
  - **Left for later:** a staff screen for messages and resending (the communications tab), the "stuck in sending"
    and failed messages in the work queue (D-0069), per-backend throttling, batches split into chunks.
- **Reason:** #23, 2026-11-27. Open for the owner to overrule.
- **Status:** accepted by the owner, 2026-11-27.

## D-0140: The user model

- **Decision:** D-0031 asked for a custom user model from the first migration; the code so far used Django's
  `auth.User` (logins by username), and D-0130 tracked it through proxy models in `open_ams.history`. #24 builds the
  custom model now, before anything is released:
  - **`open_ams.accounts`**, a new app beside groups in the module stack (it sends login codes through
    notifications), holds `User` (`AUTH_USER_MODEL = "accounts.User"`): Django's `AbstractUser` without `username`,
    `email` as the login name, unique and also unique ignoring case. A user created without a password gets an
    unusable one; they log in by emailed code or set a password through a reset (D-0078).
  - **History:** `User` is tracked by `@track` in its own app (password hash and `last_login` left out, as in D-0130),
    and its role and permission links through proxies there. The roles (`auth.Group`) stay tracked in
    `open_ams.history`. This supersedes the part of D-0130 that put the account proxies in `open_ams.history`.
  - **Migrations:** `accounts.0001_initial` is new, and `history.0001_initial` is regenerated (the old `0001` and
    `0002` are gone). Nothing has been released and no install exists, so no data moves (D-0098 applies from the
    first release); a development database must be recreated.
  - Other code follows: `import_file --user` takes an email address; the demo's staff user is
    `demo-staff@example.org` (D-0137).
- **Reason:** #24, 2026-11-27. Swapping the user model later needs hand-made data migrations; before v0.1 it costs
  only regenerated migrations. Open for the owner to overrule.
- **Status:** accepted by the owner, 2026-11-27.

## D-0141: Logins

- **Decision:** #24 builds logins on django-allauth 65 (`allauth.account`, `allauth.mfa`) in `open_ams.accounts`:
  - **Ways in (D-0078):** email and password, a 6-character code sent by email (valid 10 minutes), or a passkey
    (WebAuthn, also usable as a second factor). allauth has no emailed sign-in link, so the "code or link" of D-0078
    is the code only. Google and Microsoft sign-in are not built (allauth's `socialaccount` can add them later).
  - **No self-signup:** accounts are made by staff, the importer or a later portal flow; the signup page is closed.
    Unknown addresses get no message (`ACCOUNT_PREVENT_ENUMERATION` stays on, unknown-account mails off).
  - **Addresses:** each login keeps an allauth address record for `User.email`; a login code or password reset
    confirms it. A person changing their address confirms the new one by code before it replaces the old.
  - **Who is staff:** anyone who can open the staff shell (`is_staff`, a superuser, or a role granting
    `wagtailadmin.access_admin`, as the starter roles do), not only `is_staff`.
  - **Staff MFA:** a staff user without TOTP or a passkey is sent to the MFA page on every request until they add one
    (recovery codes alone do not count). Members may add MFA but need not.
  - **Passwords:** at least 12 characters, not too like the account's own details, and not found in Have I Been
    Pwned's breached-password list (range API with padding: only 5 hash characters leave the server). If the
    service cannot be reached the check falls back to Django's common-password list and logs a warning;
    `OPEN_AMS_PASSWORD_BREACH_CHECK=local` uses that list only (for installs without outbound access).
  - **Lockout and rate limits:** allauth's rate limits: 10 failed logins a minute per IP, and
    `OPEN_AMS_LOGIN_FAILURES` (5) per `OPEN_AMS_LOCKOUT_MINUTES` (15) per account; allauth's other limits (codes,
    resets, confirmations) at their defaults. Rate-limit counters live in a database cache table (`open_ams_cache`,
    created by migration `accounts.0002`) so they hold across worker processes without Redis.
  - **Sessions (D-0100):** staff sessions end 8 hours after login or after 30 minutes idle
    (`OPEN_AMS_STAFF_SESSION_HOURS`, `OPEN_AMS_STAFF_IDLE_MINUTES`); member sessions last 14 days
    (`OPEN_AMS_MEMBER_SESSION_DAYS`). Cookies are secure outside `DEBUG`, SameSite Lax. A password change ends the
    person's other sessions (Django's session hash) and keeps the current one.
  - **Messages:** login codes, reset links and confirmation codes go through `open_ams.notifications` as secret kinds
    (no merge data kept); allauth's security notices (password changed, MFA added or removed, and so on) are one
    kind, `accounts.security_notice`, with the event as its merge field. Recipients are plain addresses, not people
    records (the person may have no login link yet).
  - **Wagtail:** `/admin/login/` sends to the allauth login; Wagtail's own password and email screens are off.
    After login staff go to the admin and members to the MFA page until the portal exists (#25).
  - **Not in the catalogue:** accounts are not a reporting source; login data is reached through people.
- **Reason:** #24, 2026-11-27. allauth covers codes, passkeys, MFA and rate limits in one maintained package;
  the database cache avoids a new service. Open for the owner to overrule.
- **Status:** accepted by the owner, 2026-11-27.

## D-0142: Portal shell details

- **Decision:** #25 builds the member portal shell (D-0075) as the app `open_ams.portal` at `/portal/`:
  - **Place:** a layer of its own in the import-linter contract, above `groups` and `accounts` and below
    `memberships`, so later modules can add portal pages and the portal can read people and logins.
  - **Pages:** a registry, `open_ams.portal.register_page(PortalPage(key, label, url_name, order, show=...))`, called
    from a module's or layer's `AppConfig.ready`; the navigation and the home page list the registered pages the
    request may see. The shell registers Home and Profile.
  - **Login pages:** allauth's pages (login, codes, password, email, MFA) use the portal look through an override of
    `allauth/layouts/base.html` (the portal app sits before allauth in `INSTALLED_APPS`); our own `account/login.html`
    drops allauth's "sign up first" line because sign-up is closed (D-0141). Members land on `/portal/` after login
    (`LOGIN_REDIRECT_URL`); staff still go to the staff shell; logout returns to the login page.
  - **Profile through the field policy (D-0106):** the page shows the fields of the person's own record that the
    member actor may see and offers a form only for the fields they may edit (as the policy stands after layers);
    sensitive fields stay hidden until switched on (D-0133); custom fields follow their definitions' see and edit
    lists. Contact points (email addresses, phones, addresses) are listed through the member's record scopes; a row
    outside the scope is a 404. Adding or removing a contact point needs edit access to every required field of it;
    a row saved as preferred unsets the other preferred row of the same type. Login email, password and two-step
    settings link to allauth's pages.
  - **No person:** a login with no person record sees a short notice (the association links it), not an error.
  - **Theming:** CSS custom properties (`--portal-*`) in `portal/portal.css`; an association overrides them with its
    own stylesheet for now. Theme settings in the staff shell come with the website work. The site name comes from
    `OPEN_AMS_SITE_NAME`.
  - **Accessibility (D-0077):** mobile first; skip link, visible focus, 44 px buttons and 24 px links, an error
    summary on forms, `autocomplete` on personal fields. `tests/portal/test_accessibility.py` runs axe-core (through
    `axe-playwright-python`, dev dependency with `playwright`) on every portal and login page at phone and desktop
    widths, marked `browser`. It finds Chromium through `OPEN_AMS_CHROMIUM`, Playwright's own install or
    `~/.cache/ms-playwright`; without one it skips locally and fails in CI, where the check job installs Chromium.
  - **Demo:** the demo gives the first member a login, `demo-member@example.org`, with no usable password (sign in with
    an emailed code), and the practice-area custom field is visible and editable by the member.
- **Reason:** #25, 2026-11-27. A registry keeps the portal open to modules and layers without editing it; reusing
  allauth's pages keeps one login flow; the field policy is the one place that says who sees and edits what. Open for
  the owner to overrule.
- **Status:** accepted by the owner, 2026-11-27.

## D-0143: Security headers

- **Decision:** #26 carries out the header part of D-0100 and the site-wide CSP of D-0102:
  - **Content Security Policy** through Django 6's built-in support (`SECURE_CSP`), sent on every page: scripts,
    styles, fonts, connections and frames from our own site only, images from our site and `data:` (the favicon
    placeholder and allauth's TOTP QR code), no plugins (`object-src 'none'`), forms post only to our site,
    `base-uri 'self'`, framed only by our own pages. No inline scripts or styles, except one style attribute allowed
    by its hash: allauth's hidden "pending change" form (`display: none`) on the email and phone pages.
  - **Staff shell:** the Wagtail admin still writes inline scripts (date widgets, inline panels, workflow actions),
    so pages under `/admin/` get the same policy with `'unsafe-inline'` for scripts and styles. Everything else
    (other sites, plugins, framing) stays closed there too. `open_ams.core.middleware.ContentSecurityPolicy` picks
    the policy by path.
  - **A view's own policy wins:** a view that sets one with Django's `csp_override` keeps it, even under `/admin/`.
    The payment pages (v0.3) will use this for their strict policy with subresource integrity (D-0102).
  - **No calls from staff browsers to other sites:** Gravatar pictures are off (they would send a hash of each
    login's email address) and so is Wagtail's upgrade check (releases.wagtail.org); the CSP would block both.
  - **HSTS:** one year by default outside `DEBUG` (`OPEN_AMS_HSTS_SECONDS`); `includeSubDomains` and `preload` are off
    unless the association turns them on (`OPEN_AMS_HSTS_INCLUDE_SUBDOMAINS`, `OPEN_AMS_HSTS_PRELOAD`), because they
    bind every subdomain of its address and preloading is hard to undo.
  - **Behind a proxy:** `OPEN_AMS_TRUST_FORWARDED_PROTO` makes the app trust `X-Forwarded-Proto` (needed for HSTS,
    secure cookies and links when a proxy ends TLS); off by default, since trusting it without such a proxy lets a
    client claim HTTPS. `OPEN_AMS_SSL_REDIRECT` turns on the app's own redirect to HTTPS; off by default because the
    proxy usually does it and plain-HTTP health checks would be redirected.
  - **Other headers:** `X-Frame-Options: SAMEORIGIN` and `frame-ancestors 'self'` (Wagtail's preview frames our own
    pages); `Referrer-Policy: same-origin` (portal addresses hold record identifiers); `nosniff`;
    `Cross-Origin-Opener-Policy: same-origin`. Cookies were already secure, HttpOnly (session) and SameSite Lax (#24).
  - **Checks:** `check --deploy` passes except for warnings left on purpose (W005 and W021, subdomains and preload;
    W019, same-origin framing) or set by the environment (W008, W009, W020); a test holds that list. Browser tests
    load the portal, login and staff pages in Chromium and fail on any CSP violation.
  - **`SECURITY.md`:** private reports through GitHub's private vulnerability reporting; acknowledgement within 7
    days, an assessment within 30, disclosure after 90 days or the fix; until 1.0 only the latest release (before
    v0.1, `main`) gets fixes. GitHub offers private vulnerability reporting on public repositories, so the owner
    turns it on when the repository goes public.
- **Reason:** #26, 2026-11-27. Django's own CSP needs no new package; a strict policy everywhere members go, and the
  loosest the Wagtail admin needs where only staff with MFA go, measured in a browser rather than guessed. The HSTS
  options that are hard to undo stay the association's choice. Open for the owner to overrule.
- **Status:** accepted by the owner, 2026-11-27.

## D-0144: Monitoring details

- **Decision:** #27 carries out D-0099:
  - **Where:** a package `open_ams.observability` (not a Django app: no models), the lowest layer in the
    import-linter contract. Modules add their own counts with `register_gauge` in a `metrics.py` imported from their
    `AppConfig.ready`.
  - **Logs:** one JSON object per line (`time` in UTC, `level`, `logger`, `message`, and during a request
    `request_id`, `user_id`, `route`), on **standard error** rather than the standard output D-0099 named: management
    commands print their results on standard output (`dumpdata > file`), and container log collectors read both.
    `OPEN_AMS_LOG_FORMAT` (`json`, or `text` by default when `DEBUG` is on) and `OPEN_AMS_LOG_LEVEL` (default INFO).
    One access line per request (method, route, status, duration, user ID). What could leak personal data is cut in
    the formatter: an exception is written as its type, its causes' types and its frames, never its message (a
    unique-constraint error quotes the value); a request path in a Django line becomes the route (paths hold record
    IDs and one-time keys such as password-reset links); a Procrastinate line's job call loses its arguments; from
    `extra` only our own `fields` are written. SQL is never logged, even at DEBUG. The text format for developers
    keeps full tracebacks.
  - **Request IDs:** a well-formed `X-Request-ID` from the proxy (8 to 64 letters, digits, `.`, `_`, `-`) is kept,
    otherwise a new one is made; it goes back in the response's `X-Request-ID`.
  - **Health:** `/healthz` touches nothing (a database outage does not get web processes restarted); `/readyz` checks
    the database and, until it has once seen them all applied, the migrations. Both, and `/metrics`, are answered by
    the first middleware, before the host check and the HTTPS redirect, since checks and scrapers call the pod's own
    address over plain HTTP; they are not logged or counted. A failing `/readyz` names the check, never the error.
  - **Metrics:** `/metrics` answers 404 until `OPEN_AMS_METRICS_TOKEN` is set, then needs it as a bearer token (401
    otherwise). An unprotected endpoint relying on the ingress was not chosen: one forgotten ingress rule would
    publish it. `prometheus-client`: `open_ams_http_requests_total` (method, route, status) and
    `open_ams_http_request_duration_seconds` (method, route), labelled by URL pattern; gauges read at each scrape:
    `open_ams_jobs` (queue, status: todo, doing, failed), `open_ams_jobs_stuck`, `open_ams_messages` (status:
    queued, sending, failed, bounced, complained; delivered ones are left out since records are kept for years).
    Several web processes share counts through `PROMETHEUS_MULTIPROC_DIR`.
  - **Errors:** `sentry-sdk` (a regular dependency, idle until `OPEN_AMS_SENTRY_DSN` is set; works with Sentry and
    GlitchTip), Django integration, `OPEN_AMS_SENTRY_ENVIRONMENT`. Each event is rebuilt from an allow-list (exception
    types and frames with source lines but no variables, level, logger, the log template without its values, request
    method, route, request ID, user ID, release, environment, runtime); messages, URLs, headers, cookies, bodies,
    breadcrumbs and extra data are dropped. No performance tracing.
- **Reason:** #27, 2026-11-27. The standard Prometheus and Sentry clients instead of home-grown ones; allow-lists
  rather than pattern scrubbing, since a missed pattern leaks and a missed field only loses detail; probes ahead of
  the host check so Kubernetes and Compose need no special host names. Open for the owner to overrule.
- **Status:** accepted by the owner, 2026-11-27.

## D-0145: Container image and Compose details

- **Decision:** #28 carries out D-0023 and D-0094:
  - **Image:** a `Dockerfile` at the top of the repository, built in two stages with `uv sync --locked --no-dev`
    on the official `python:3.14-slim` (Debian trixie); the app is installed as a package, not copied as source. Runs
    as uid 10001. The command picks the role: gunicorn (the default), `django-admin worker`, `django-admin migrate`.
    `django-admin` with `DJANGO_SETTINGS_MODULE` set in the image, so `manage.py` stays out of it. No system
    packages are added: the C in the image comes inside the locked wheels (psycopg-binary with libpq, cryptography
    with OpenSSL, Pillow and pillow-heif with their image libraries). A distroless base was not chosen: none ships
    Python 3.14, and copying an interpreter into one is more to maintain than it saves.
  - **WeasyPrint deferred:** D-0023 puts WeasyPrint and its system libraries in the image; nothing makes PDFs yet, so
    they are added with the first feature that does (letters or invoices). The image is smaller until then.
  - **Static files:** WhiteNoise right after Django's security middleware (static files keep `nosniff` and HSTS).
    When `STATIC_ROOT` is set, as in the image, collected files get content-hashed names, are kept compressed and are
    cached for good; without it (development, tests) files come from the apps unchanged. Static requests are counted
    in the metrics under one route, `static`, and get no access line (a page load fetches several).
  - **Uploads:** `MEDIA_ROOT` on a `media` volume shared by web and worker. Caddy serves only image renditions
    (`/media/images/`); original uploads are not served, and documents go through Wagtail's view
    (`WAGTAILDOCS_SERVE_METHOD = "serve_view"`), which checks permissions.
  - **gunicorn:** settings in `open_ams.gunicorn_conf` (`WEB_CONCURRENCY`, default 3; `OPEN_AMS_WEB_PORT`;
    `OPEN_AMS_WEB_TIMEOUT`); no gunicorn access log (the app writes its own, without paths); control socket off;
    `PROMETHEUS_MULTIPROC_DIR` defaults to `/tmp/prometheus` for the web processes only, emptied at start, a dead
    worker's files marked (D-0144). gunicorn does not decide HTTPS: Django does, by `OPEN_AMS_TRUST_FORWARDED_PROTO`.
  - **Compose** (`deploy/compose/`): `db`, `web`, `worker`, `caddy` as D-0094 lists, plus a one-off `migrate` service
    (the migration job of D-0098) that `web` and `worker` wait for. App containers run with a read-only file system,
    a `/tmp` in memory, no capabilities and `no-new-privileges`. `web`'s health check is `/readyz`. `db` is in a
    Compose profile turned on by `COMPOSE_PROFILES=db` in `.env`, so an outside PostgreSQL needs no file edits. Caddy
    adds an `X-Request-ID` per request. The development database's Compose project is renamed `open-ams-dev` (its
    volume keeps its name), so it never collides with an install named `open-ams`.
  - **Checks:** `tools/compose-smoke.sh` starts the Compose setup on `https://localhost` with a given image, checks it
    (readiness, HTTPS redirect, HSTS behind the proxy, hashed static files, metrics, uploads not served, worker up)
    and removes it; a CI job, "image and Compose", builds the image and runs it on every pull request. It is not one
    of the required checks (D-0129) until the owner makes it one.
- **Reason:** #28, 2026-11-27. The lightest layout that keeps one image (D-0023) and needs no hand edits to change
  databases or upgrade. Open for the owner to overrule.
- **Status:** accepted by the owner, 2026-11-27.

## D-0146: Backup details

- **Decision:** #29 carries out D-0097 for one server:
  - **Where it runs:** a `backup` service in `deploy/compose/`, in a Compose profile (`COMPOSE_PROFILES=db,backup`),
    on its own image built from `deploy/compose/backup/` (the official `postgres:18` image for `pg_dump` 18, plus
    Debian's `age` and `rclone`). The app image stays without a PostgreSQL client. It runs as uid 10001 (the app's),
    read-only, no capabilities, and sleeps until `OPEN_AMS_BACKUP_AT` (default 01:30, before the 02:30 pruning)
    every night. Its settings are in a separate `backup.env` that only it and `restore` read, so the storage keys are
    not in the web and worker containers.
  - **What a backup is:** one file per night, `open-ams-<UTC time>.tar.age`: a tar of the `pg_dump` custom-format
    dump, the row count of every table read in the dump's own snapshot (so a restore can be checked exactly), a
    manifest (time, server version, media file count and bytes) and the media files, streamed through `age` to the
    association's public key(s) and straight to storage (no encrypted copy on the server). age, not GPG: one short
    public key, nothing else to manage. The private key never goes on the server.
  - **Where it goes:** any rclone remote (`OPEN_AMS_BACKUP_REMOTE`), configured by `RCLONE_CONFIG_<NAME>_*`
    variables; the example is S3-compatible storage. `daily/` keeps 30, `monthly/` keeps 12 (the first backup of each
    UTC month is copied there); both settings.
  - **Restore:** `docker compose run --rm -T restore --test|--live NAME|latest < key.txt`. The key is piped in (or
    mounted), so it need not be stored on the server. `--test` restores into a scratch database
    (`open_ams_restore_test`, dropped after) and checks the row count of every table and the media file count and
    bytes against the backup, printing key tables; `--live` refuses while other connections are open (stop `web` and
    `worker`) and without `--yes`, then replaces the `public` schema and the media files, and checks the same way.
    The backup is downloaded and decrypted before anything is dropped.
  - **What the app knows:** each run writes a `backups.BackupRun` row with plain SQL (kind, status, times, file name,
    size, table count, the failed step; nothing personal). `open_ams_backup_last_success_timestamp_seconds` (backup,
    restore_test) is always in `/metrics`; with `OPEN_AMS_BACKUP_CHECK` on (Compose turns it on), a check at 08:00
    logs an error when no backup succeeded for 26 hours (an install younger than that is spared), a warning when no
    test restore succeeded for 92 days and an error when the last one failed, and `open_ams_backup_missed` is 1. The
    work queue and dashboard entries of D-0097 come with those screens (v0.2), reading `open_ams.backups.health`.
    Run records are pruned after a year.
  - **Not here:** Kubernetes (WAL archiving and point-in-time recovery, D-0097) is for the Helm chart; an outside
    PostgreSQL works with the same service as long as `pg_dump` 18 can reach it.
- **Reason:** #29, 2026-11-27. The lightest set-up that keeps backups encrypted before they leave the server, needs
  no host cron or tools beyond Docker, and makes the quarterly test restore one command with a pass/fail answer.
  Open for the owner to overrule.
- **Status:** accepted by the owner, 2026-11-27.

## D-0147: Release build details

- **Decision:** #30 carries out D-0103's release build:
  - **Workflow:** `.github/workflows/release.yml` runs on a `v*` tag and by hand. It builds two images, the app
    (`ghcr.io/jeremeybingham/open-ams`) and the backup service (`ghcr.io/jeremeybingham/open-ams-backup`), with a
    fresh base image each time. A tag `vX.Y.Z` publishes `X.Y.Z`, `X.Y` and `latest`; a pre-release tag
    (`v0.1.0-rc.1`) only its own; a run by hand publishes `test-<commit>` and never moves `latest`. amd64 only for now.
  - **Scan and SBOM:** Trivy (its pinned container image, no third-party action) scans before anything is pushed and
    fails the run on a HIGH or CRITICAL vulnerability that has a fix; it also writes the SBOM (SPDX JSON). One tool for
    both. Code-scanning upload (SARIF) is left out: it needs GitHub Advanced Security on a private repository.
  - **Signing:** once the repository is public, cosign signs keyless (the workflow's GitHub OIDC identity, recorded in
    Sigstore's public log) and attaches the SBOM as a signed attestation; the run verifies both. While it is private,
    the same steps use a key made for that run and send nothing to the public log, which would name the repository
    before the going-public check (D-0115); the switch is the repository's visibility, read by the workflow. GitHub's
    own build attestations are not used: they need a public repository or Enterprise Cloud.
  - **Tags while private:** a release tag fails the run while the repository is private, because the history rewrite
    at going public (D-0127) would leave the tag and its image pointing at commits that no longer exist. Trials run by
    hand.
  - **Image contents:** the scan found packages that never run: the base image's pip (with vendored msgpack,
    urllib3 and setuptools) in the app image and `gosu` (an old Go runtime) in the backup image. Both are removed.
    Both images install Debian's security updates at build (`apt-get upgrade`), so a fix is not held back until the
    base image is rebuilt; no packages are added to the app image (D-0145 still holds).
  - **Compose:** the backup service pulls `OPEN_AMS_BACKUP_IMAGE` (default the published `latest`, set to the same
    release tag as `OPEN_AMS_IMAGE`) instead of building on the server, so the install needs no `backup/` folder.
    `tools/compose-smoke.sh` takes the backup image as a second argument.
- **Reason:** #30, 2026-11-27. The owner chose to build the full release path while private and switch to keyless
  signing and real tags at going public. The lightest set: Docker, Trivy and cosign, one third-party action
  (`sigstore/cosign-installer`). Open for the owner to overrule.
- **Status:** accepted by the owner, 2026-11-27.

## D-0148: Client addresses behind a proxy

- **Decision:** `OPEN_AMS_TRUSTED_PROXY_COUNT` (default 0) sets allauth's `ALLAUTH_TRUSTED_PROXY_COUNT`: the number of
  proxies that append to `X-Forwarded-For`, so allauth takes the client's address from that header instead of the
  peer's. The Compose install sets it to 1 (Caddy). Login, logout and failed-login records (`open_ams.history`) take
  their address from the same allauth method, so they match the rate limits.
- **Reason:** #31, 2026-11-27. Reading the login code for the load test: behind Caddy every request came from Caddy's
  address, so allauth's per-address limits counted the whole site as one client: 30 logins a minute for everyone,
  under the D-0104 peak of about 67, and ten failed logins a minute by anyone would block every login. Login records
  all showed Caddy's address. A count, not a header name, because Caddy appends and a client can write its own
  `X-Forwarded-For` first. Open for the owner to overrule.
- **Status:** accepted by the owner, 2026-11-27.

## D-0149: Load test method

- **Decision:** #31 measures D-0104 and D-0110 with `tools/load-test.sh`:
  - **The server:** the Compose install (web, worker, PostgreSQL, Caddy) inside a Docker-in-Docker container limited
    to the minimum server, 2 CPUs and 4 GB with no swap, so every service shares the one budget as on a real server.
    Locust runs outside the box. The box's memory and CPU, and each service's, are sampled every 15 seconds.
  - **The peak hour:** a fifth of D-0104's 20,000 portal logins a day, 4,000 visits an hour. A visit is the login
    page, logging in, the portal home, the profile and logging out; one visit in five opens the details form and saves
    it. Payments and the bill run are not built yet: they join the test in v0.3 (D-0104).
  - **Staff:** 10 staff logged in at the same time (password and authenticator code), each opening a page every 5 to
    15 seconds: a page of the people list, a search by part of a name, or a member page.
  - **Data:** `demo_data` with 10,000 members; `loadtest/prepare.py` gives 2,000 of them and 20 staff logins (one
    password hash shared, known TOTP secrets). Never on a real install.
  - **Client addresses:** each visit sends its own invented address in `X-Forwarded-For` and the box trusts two
    proxies (that header and Caddy, D-0148), so the per-address login limits count members as on a real install.
  - **Locust:** run with `uv run --with locust==2.47.0`, not a project dependency.
- **Reason:** #31, 2026-11-27. A limited container is the lightest way to hold the whole install to the minimum
  server on one machine; the staff count is a guess for a small association's office at its busiest. Open for the
  owner to overrule.
- **Status:** accepted by the owner, 2026-11-27.

## D-0150: Password hashes with Argon2

- **Decision:** passwords are hashed with Argon2id (`django.contrib.auth.hashers.Argon2PasswordHasher`, from the
  `django[argon2]` extra, argon2-cffi) with Django's settings for it: 100 MB of memory and two passes. PBKDF2 stays
  second in `PASSWORD_HASHERS` to check hashes made before; Django rehashes each with Argon2 at its next login.
- **Reason:** #31, 2026-11-27. The load test (D-0149) on the minimum server measured a member login at 630 ms median
  and 790 ms for 95% with Django's PBKDF2 (1.5 million rounds), the only page past the 500 ms target; every other
  page stayed under 130 ms for 95%. Argon2 hashes in about 40 ms here and is the hasher Django and OWASP recommend
  first. Its memory (100 MB a hash while it runs) is within the minimum server: at most one hash per web process.
  The owner approved changing the hasher if login missed the target.
- **Status:** accepted by the owner, 2026-11-27.

## D-0151: The minimum server after the load test

- **Decision:** the minimum server stays **2 CPUs, 4 GB of memory and 40 GB of disk** (D-0094), now measured. One
  install's footprint is about 350 MB before PostgreSQL at rest, 470 MB after the peak hour, against the 0.5 to 1 GB
  estimate; PostgreSQL adds about 130 MB, and 10,000 members take 56 MB of database. Results:
  [`load-test.md`](load-test.md).
- **Reason:** #31, 2026-11-27. With Argon2 (D-0150) the D-0104 peak hour (4,000 portal visits and 10 staff) gave 95%
  of all requests under 300 ms and member logins under 400 ms, no failures, at most 884 MB of the 4 GB and 1.1 of
  the 2 CPUs. Memory alone would allow 2 GB, but the test does not have payments or the bill run yet (v0.3), and
  backups, upgrades and PostgreSQL's cache need room; Argon2 uses both CPUs during a login. Lowering the minimum
  waits for the v0.3 run. One limit: the box ran on a desktop CPU, which is faster per core than a typical cloud vCPU.
- **Status:** accepted (owner, 2026-11-27).

## D-0152: Dated catalogue fields

- **Decision:** a catalogue `Field` may be marked `dated=True`: it holds the row's own in-force dates (a membership's
  join and end dates, a term's start and end, a relationship's or group membership's start and end). As-of reports
  (D-0072, #78) filter on those to show what held on a date. Every other field holds its current value only; a field
  gets dated history when its own change records exist (status moves in #69).
- **Reason:** #68, 2026-11-27. The issue asks for dated history marked for as-of reports. Marking the date fields
  is the lightest form that tells the report builder which fields it may use for "as of"; reading values out of the
  change history for every field would be slow and is not needed yet. Open for the owner to overrule.
- **Status:** accepted by the owner, 2026-11-27.

## D-0153: Membership types, eligibility checks and benefits as data

- **Decision:**
  - **Eligibility checks** are child rows of a type: a check key from the registry (`open_ams.memberships.registry`)
    and generic settings (a number, another membership type, a code); each check names the settings it uses, and
    staff edit the rows inline on the type's screen. The core checks are minimum age, maximum age and holds another
    membership type; the credential check comes with #72. A row whose check is no longer registered fails the holder
    with a reason.
  - **Benefits** are flag keys registered by the core (portal, directory, member prices, voting) and by layers.
  - **A layer's types** (`register_type`) are created by `migrate` when their code is missing and never changed after,
    so staff edits stay.
  - **Requirements** (#74) sit above memberships and will point at the types they apply to; the type stores no link.
- **Reason:** #68, 2026-11-27, following D-0034 and D-0025. Generic settings keep checks as data without a rule
  language (D-0039) or one table per check. Installing layer types once lets staff rename them. Open for the owner
  to overrule.
- **Status:** accepted by the owner, 2026-11-27.

## D-0154: Memberships

- **Decision:** a membership is held by one person or one organization, as its type allows, with an association:
  `OPEN_AMS_ASSOCIATION` unless another association is chosen. It has D-0036's statuses now (active by default);
  moves between them come with the lifecycle service (#69). Types, persons and organizations that hold a membership
  cannot be deleted; a people merge moves memberships to the survivor. The "holds another type" check counts
  memberships that are active or provisional and not ended, with any association.
- **Reason:** #68, 2026-11-27, following D-0035 and D-0036. The status column is needed now for renewal due and the
  holds check; keeping memberships from vanishing with their holder keeps history and future invoices whole. Open
  for the owner to overrule.
- **Status:** accepted by the owner, 2026-11-27.

## D-0155: Term dates

- **Decision:** an anniversary term runs the type's length from its start (31 January plus a month ends 27 February).
  A calendar term ends the day before the next renewal date: the type's renewal day (1 to 28, so it exists in every
  month) and month, then every term length after it; a first term from the join date is therefore short (proration
  is billing's, v0.3). A renewal starts the day after the latest term. Terms of one membership never overlap (a
  database exclusion constraint). How a term was granted is one of join, renewal, reinstatement, import or staff; a
  join or renewal runs the type's eligibility checks, the others may skip them. A membership is renewal due from the
  day after its latest term ends until the grace period is over.
- **Reason:** #68, 2026-11-27, following D-0037. Days 29 to 31 would need a rule for short months; a short first term
  keeps every member of a calendar type renewing on the same day. Open for the owner to overrule.
- **Status:** accepted by the owner, 2026-11-27.

## D-0156: Membership type screens

- **Decision:** staff manage membership types under Settings in the Wagtail admin (a Wagtail `ModelViewSet`), with
  Wagtail's permission checks routed to the permission service (`open_ams.permissions.wagtail.ServicePermissionPolicy`,
  usable by any viewset). The membership role adds and changes types; only the executive role deletes them; other
  starter roles see them.
- **Reason:** #68, 2026-11-27, following D-0138 and D-0106. A viewset gives list, add, edit and inspect screens with
  inline checks at little cost. Deleting a type is rare and a type in use cannot be deleted anyway. Open for the owner
  to overrule.
- **Status:** accepted by the owner, 2026-11-27.

## D-0157: The table of membership moves

- **Decision:** the allowed moves are a table in `open_ams.memberships.lifecycle.ALLOWED`. An application
  (applied) becomes rejected, withdrawn, provisional or active; a rejected or withdrawn application can be reopened
  (back to applied). Provisional moves to active, withdrawn, suspended, lapsed, terminated, resigned or deceased;
  active and suspended move to each other and to lapsed, terminated, resigned or deceased. Lapsed, terminated and
  resigned go back to active (a reinstatement on its effective date) or to deceased. Deceased is final. A move to an
  ending state (rejected, withdrawn, lapsed, terminated, resigned, deceased) sets the membership's end date to the
  effective date; a move to applied, provisional or active clears it. A move cannot take effect before the join
  date.
- **Reason:** #69, 2026-11-27, following D-0036. Reopening an application and recording a death from any held state
  are common; a death recorded in error is fixed by a correction outside the table. Open for the owner to overrule.
- **Status:** accepted by the owner, 2026-11-27.

## D-0158: Who may suspend or terminate

- **Decision:** a move to suspended or terminated needs a person: either one staff member's own move on the status
  page (`source=staff` with the user), or a membership batch a staff member confirmed. A job, an import or a layer
  that wants to suspend or terminate prepares a batch (`batches.prepare_batch`); staff take memberships out and
  confirm or cancel it, once. Confirming makes the moves at once in the request, each in its own savepoint; a
  membership that can no longer make the move is recorded on its batch item and the rest go ahead.
- **Reason:** #69, 2026-11-27, following D-0041. A staff member moving one membership by hand is already a person's
  decision; batches are for moves a machine proposes. Batches are sized by the association (hundreds, not
  millions), so running them in the request is simpler than a job. Open for the owner to overrule.
- **Status:** accepted by the owner, 2026-11-27.

## D-0159: Moves dated ahead

- **Decision:** a move whose effective date is after today (the association's time zone) is stored as scheduled.
  The job `open_ams.memberships.apply_status_moves` runs daily at 00:05 and applies every scheduled move whose day
  has come, oldest first, checking each against the table again. A move no longer allowed (the membership moved
  meanwhile) is cancelled with the reason as its note. Staff can cancel a scheduled move on the status page.
- **Reason:** #69, 2026-11-27, following D-0036. Cancelling rather than failing keeps the job from stopping on one
  membership and leaves the reason where staff see it. Open for the owner to overrule.
- **Status:** accepted by the owner, 2026-11-27.

## D-0160: The grace job

- **Decision:** renewal due is not stored: it stays computed from the latest term and the type's grace period
  (`Membership.renewal_due`). After applying scheduled moves, the same daily job moves to lapsed every active or
  provisional membership whose grace period is over, effective the day after grace ends, with the reason
  `grace_ended` and source `job`. A membership with a move already scheduled is left alone.
- **Reason:** #69, 2026-11-27, following D-0037 and D-0155. A stored flag would need its own job and could disagree
  with the terms; leaving scheduled memberships alone respects a move staff already planned. Open for the owner to
  overrule.
- **Status:** accepted by the owner, 2026-11-27.

## D-0161: Status labels, reasons, the signal and layer codes

- **Decision:** the ten states have one label row each (`StatusLabel`), made by a data migration; staff rename them
  under Settings and cannot add or delete them. Staff screens show the renamed labels; reporting choices keep the
  built-in labels. Reasons are a code list (`StatusReason`) with starter entries. `signals.status_changed` is sent
  for every applied move inside the transaction that applies it, so a layer's handler that fails rolls the move
  back. Layers map their own codes onto core states with `registry.register_status_codes(StatusCodes(...))`: each
  state has at most one code per system, and one code may stand for several states (M1's I).
- **Reason:** #69, 2026-11-27, following D-0033, D-0025 and D-0036. Sending inside the transaction keeps a layer's
  record (an M1 update queued) in step with the move. Open for the owner to overrule.
- **Status:** accepted by the owner, 2026-11-27.

## D-0162: Lifecycle screens and permissions

- **Decision:** the status page of a membership (from the memberships panel on the member page) shows its status
  changes and lets a user with `memberships.move_membership` make a move or cancel a scheduled one. Membership
  batches have their own menu item: a list, a screen to prepare a batch (by types and current statuses) and a batch
  page to take memberships out and confirm or cancel (`memberships.confirm_membershipbatch`). The executive and
  membership starter roles get both permissions; the accounting, education and read-only roles see status changes
  and batches.
- **Reason:** #69, 2026-11-27, following D-0138 and D-0106. Open for the owner to overrule.
- **Status:** accepted by the owner, 2026-11-27.

## D-0163: The work queue

- **Decision:**
  - The "Needs attention" queue (D-0069) is a platform app, `open_ams.attention`, in the import layers below the
    domain modules and above `open_ams.demo` (which moves down one layer; it only needs the permission service).
    Each app registers its **queue sources** in an `attention.py` (`register_source(QueueSource(kind, label,
    permission, items))`); `items(subject)` yields `Item(key, title, since, url, detail)` oldest first, reading
    through the permission service (`scoped` on the source's catalogue rows).
  - Staff see a source only with its permission: possible duplicates need `people.merge_person`, import errors
    `imports.view_importrun`, failed message deliveries `notifications.view_message`, batches waiting for review
    `memberships.confirm_membershipbatch`, and failed and stuck background jobs a new
    `attention.view_job_problems`, granted to the executive role.
  - Item titles and details carry no names or addresses (record numbers, the kind of message, the batch title); the
    linked screen shows the record through the field policy. Duplicates link to the first person's member page,
    messages to the person's page; imports and jobs have no screen yet, so their items have no link and are cleared
    with "done".
  - `ItemState` (change history on) stores assignment (any active login holding a role), snooze (a day, a week,
    30 days) and done, by kind and key. A done item stays out of the queue; a snoozed one is listed only when asked
    for and is left out of the counts.
  - A source lists at most 500 items, oldest first, and the screen says when there are more. The counts on the
    dashboard and the gauge `open_ams_attention_items{kind}` count open items (not done or snoozed) up to that limit.
- **Reason:** #70, 2026-11-27, following D-0069, D-0106 and D-0099. Computing items keeps the queue from going stale;
  the limit keeps one large import's duplicates from making the screen slow. Titles without names mean the queue
  needs no field policy of its own. Open for the owner to overrule.
- **Status:** accepted by the owner, 2026-11-27.

## D-0164: Membership applications

- **Decision:**
  - A membership type takes online applications only when staff turn on **"takes online applications"**; the type
    then lists its **questions** (key, wording, short text, long text, yes/no or a choice; required by default) and
    its **checklist steps**, chosen from a code list under Settings (starter steps: orientation attended, board
    approval, documents received).
  - Submitting makes the **membership in `applied`** (so where an application stands is the membership's status,
    through the one lifecycle service) and an `Application` holding the answers and one open `ApplicationStep` per
    checklist step. A person may not apply for a type they already hold or have applied for; after a rejection they
    may apply again.
  - **Checks:** the type's eligibility checks (D-0153) and every check a layer registers with
    `open_ams.memberships.registry.register_application_check` run on submission and again on approval (staff may
    also run them again). Results are stored on the application; a failed check is shown to staff and in the queue
    item's detail and rejects nothing on its own.
  - **Approval** (new permission `memberships.decide_application`, plus `memberships.move_membership`; executive and
    membership roles) sets the **join date to the day of approval**, moves the membership to provisional while steps
    are open or straight to active when none are, and grants the first term. **Ticking** the last open step of a
    provisional membership moves it to active (reason `conditions_met`). **Rejection** moves it to rejected with the
    staff note, which the applicant does not see.
  - Messages `memberships.application_received`, `_approved` and `_rejected` (D-0139); a person without an email
    address still applies, and the miss is logged by id.
  - The member sees their own applications (type, status, when sent and decided) and the steps (which, done or not),
    not the check results or the staff note. **Answers** are shown on the staff screen to anyone who may view
    applications; the catalogue does not list them (no JSON field type yet).
  - Waiting applications appear in "Needs attention" (D-0163) for holders of `memberships.decide_application`, titled
    by type and person number.
  - **Limits for now:** persons only (organization applications come with the firm work); the applicant needs a login
    linked to a person record, because signup stays closed (D-0141), so a newcomer is set up by staff first; payment
    with the application comes with billing (v0.3); steps are ticked by staff (an event ticks them in v0.4).
- **Reason:** #71, 2026-11-27, following D-0038, D-0036 and D-0069. Making the membership at submission keeps one
  status for one record and puts every move through the lifecycle service. Setting the join date at approval means
  terms start when the person is admitted. Open for the owner to overrule, in particular the closed-signup limit.
- **Status:** accepted by the owner, 2026-11-27.

## D-0165: Credentials

- **Decision:**
  - Credentials (D-0042) live in a new core module, **`open_ams.requirements`**, which sits above memberships in the
    layers contract (D-0024). It registers the **"holds a credential type"** eligibility check with the memberships
    registry, the way billing will register "paid"; the check names one credential type by its code (no region).
  - A credential has a person, a **type** (a code list under Settings with a kind: license, designation,
    certification or other; three starter types), an **issuer** (an organization, or a name as text, not both), a
    number, an optional region, issue and expiry dates, a **status** (active, pending, suspended, revoked, inactive),
    its **source** (staff, import, outside check) and when it was last checked, against what, with a short note.
  - **Valid** on a day means active, issued on or before that day (or no issue date) and not expired (expiring that
    day still counts). **Expired** is worked out from the expiry date and never stored as a status.
  - **Outside checks** are adapters a layer registers with
    `open_ams.requirements.credentials.register_adapter(CredentialAdapter(key, label, run, types))`; the core
    registers none. Staff run one from the credential screen (needs `requirements.change_credential`): when the issuer
    has the credential its status and dates replace the stored ones and the source becomes "outside check"; either
    way the check's time, the adapter's label and a note are stored. A failure to reach the issuer stores nothing;
    the log has the error, the screen a short line.
  - Staff add, change and remove credentials from a **Credentials panel on the member page**; ticking "checked today"
    with what it was checked against records a manual check. Members see their own credentials through the field
    policy (not how they were checked); there is no portal page yet.
  - Credentials have **no uniqueness rule**, so a merge simply moves them to the survivor. The importer finds the
    person by UUID, member number or email (never creates one) and matches a credential on its UUID or on the
    person's type, number and region.
  - **Not yet:** expiry reminders (with the requirement reminders, #75), scheduled outside checks, a portal page.
- **Reason:** #72, 2026-11-27, following D-0025 and D-0042. Putting credentials above memberships lets the check
  register downward without memberships knowing about credentials. Working out expiry from the date keeps one source
  of truth and needs no nightly job. Open for the owner to overrule.
- **Status:** accepted by the owner, 2026-11-28.

## D-0166: Evidence

- **Decision:**
  - Evidence (D-0040) lives in `open_ams.requirements` next to credentials (D-0165). One record holds the person, a
    **kind** (a code list under Settings; starter kinds course, continuing education, other), a title and provider,
    **hours** (not negative), the completion date, its **source** (staff, import, outside sync, member submission;
    event attendance is reserved for v0.4), who entered it, an optional file and a generic link to what made it
    (`origin`: the import run now, an event registration later).
  - A record has a **status**: pending, approved or rejected. Staff entries, imports and a layer's outside sync
    (`evidence.record`) are **approved at once**. A member's **portal submission** (`evidence.submit`) must carry a
    file and stays **pending** until staff with the new permission `requirements.decide_evidence` approve or reject it
    with an optional note; only approved evidence counts (`Evidence.objects.counted()`). Rejected evidence is kept.
    Members see their own records, the status and whether a file is attached, never the staff note.
  - Messages `requirements.evidence_received`, `_approved` and `_rejected` go to the member. Pending submissions are
    in "Needs attention" (source `pending_evidence`, oldest first, no names).
  - **Files:** PDF, JPEG or PNG, checked by their first bytes as well as their name, up to `OPEN_AMS_EVIDENCE_MAX_MB`
    (default 10). They are stored through Django's default storage under a random name (`evidence/<hex>.<suffix>`,
    the sent name kept as a field), never served by the proxy, only by the staff and portal download views after a
    permission check, always as an attachment with `nosniff` and `no-store`; they are removed when the record is
    deleted or the file replaced, once the change is committed.
  - Roles: executive and membership have everything; education adds, changes, removes and decides evidence and keeps
    the kinds list; accounting and read-only view it.
  - The import framework gives an importer the run being applied through `open_ams.imports.current_run()`, so the
    `evidence` importer links each new record to its run. It finds the person by UUID, member number or email and
    matches an existing record only on its UUID (the same course may be taken twice).
  - **Not yet:** requirement rules and their status (#74), reminders (#75), evidence from events (v0.4), virus scans.
- **Reason:** #73, 2026-11-28, following D-0040 and D-0113. Approving staff and system entries at once keeps data
  entry light; a member's claim needs a person to look at the proof. Serving files only through views keeps another
  member's certificate out of reach even with its address. Open for the owner to overrule.
- **Status:** accepted by the owner, 2026-11-28.

## D-0167: The requirement engine

- **Decision:**
  - Requirement rules (D-0039) live in `open_ams.requirements` (`RequirementRule`, a screen under Settings). A rule
    has a **rule type** with settings, no rule language. The core registers four types in `rules.py`: **credit
    hours** (approved hours of the chosen evidence kinds, any kind when none is chosen, reach a number), **a named
    course** (approved evidence of one of the chosen kinds in the cycle), **a valid credential** (of a type and,
    optionally, a region, valid on the day of the calculation) and **a document on file** (approved evidence of a
    chosen kind with a file, no older than a number of months). A layer, or billing for "paid" in v0.3, adds types
    with `register_rule_type(RuleType(key, label, evaluate, needs))`.
  - **Who:** a rule applies to people holding one of its membership types **with this association** in an
    **active, provisional or suspended** membership; their join date for the rule is the earliest of those
    memberships. Applied, lapsed and ended memberships carry no requirement.
  - **Cycles:** fixed periods from a start day, rolling from the join date, or rolling from the last completion (the
    next cycle starts on the day the last one was met; an unmet cycle stays current until it is met). The deadline is
    the cycle's last day. A **new-member window** gives someone who joins during a cycle until the join date plus
    the rule's days; whether what they do in the window also counts for the next cycle is a setting (default yes).
  - **Status** per person, rule and cycle (`RequirementStatus`, not in the change history; it is derived): **met**
    wins over **exempt**, which wins over **due** or **overdue**. Evidence completed after the deadline still counts
    for an overdue cycle, so late evidence clears it (and it may count for the current cycle too; #75 may revisit
    this). A credential rule keeps the first day it was met.
  - **Exemptions:** by type, as a field on the rule ("holders exempt", for a life or emeritus type); by person, as a
    `RequirementExemption` with a reason, from and until dates and who granted it. Members see their status, not the
    reasons.
  - **When it is worked out:** a person's statuses are recalculated **in the same transaction** whenever their
    evidence, credentials, memberships or exemptions change; a change to a rule queues a job for all its people; and
    every status is recalculated **nightly at 00:30**, after the membership moves. When a rule stops applying to a
    person (or the rule is made inactive), their due and overdue rows are removed; met and exempt rows stay as the
    record.
  - Overdue requirements are in "Needs attention" (source `overdue_requirements`, for staff who may grant
    exemptions; titles carry the record number, no name). A gauge counts statuses by rule code and state. Reports
    read the stored status through catalogue sources `requirement_rules`, `requirement_statuses` and
    `requirement_exemptions`.
  - Roles: executive has everything; membership and education add and change rules and manage exemptions;
    accounting and read-only view. Nobody edits a status by hand.
  - **Not yet:** reminders and the reinstatement suggestion (#75), "paid" (v0.3), evidence from events (v0.4).
- **Reason:** #74, 2026-11-28, following D-0039, D-0040, D-0113 and D-0165/D-0166. Recalculating a person in the same
  transaction keeps reports right straight after a change, and the nightly run catches what time alone changes
  (deadlines passing, credentials expiring). Keeping met and exempt rows keeps the record a later audit asks for.
  Open for the owner to overrule.
- **Status:** accepted by the owner, 2026-11-28.

## D-0168: Reminders and sanction batches

- **Decision:**
  - **Schedules (D-0041):** each requirement rule has reminder days before its deadline (default 90, 60 and 30) and
    after it (default 1 and 30), and optional **suspend** and **terminate** days after the deadline (terminate after
    suspend). Each credential type has reminder days before expiry (default 90, 60 and 30) and after it (default
    none). Days are counted from the deadline; a calendar date such as NAR's (suspend January 1, terminate March 1)
    is a layer setting for v0.5.
  - **The nightly run** (`consequences.run`, in the 00:30 job right after the statuses are worked out): due and
    overdue statuses get the reminder for the latest reminder day that has come; current members with this
    association get a reminder for a credential that expires or has expired, unless they hold the same type for
    longer (a renewal). After a missed night only the latest reminder goes, not every one that was missed. Each
    reminder is a `Reminder` row (person, rule or credential, deadline, offset, the message), so it goes once; a
    person without an email address gets the row and no message. Messages go through `open_ams.notifications`
    (kinds `requirements.reminder` and `requirements.credential_reminder`; merge fields carry no names or numbers).
  - **Sanctions:** on the day a rule's suspend or terminate day comes, the job prepares one membership batch per
    rule, action and day (`prepare_batch`, source "job", reason `requirement_not_met`, dated that day) with the
    memberships of overdue people the rule applies to whose move is allowed. Nothing moves until staff confirm
    (D-0042, D-0158). A `Sanction` row per person, rule, cycle and action keeps it to one batch: a batch staff
    cancel, or a person they take out, is not prepared again. If the terminate day has also come by the first run,
    only the termination is prepared.
  - **Release:** when a person's requirement stops being overdue (late evidence, an exemption), they are taken out of
    any batch still waiting for that rule, at once and in the nightly run.
  - **Reinstatement:** once a suspension from a confirmed batch has nothing overdue left on any active rule, "Needs
    attention" suggests reinstating the membership (source `reinstatement_suggested`, for staff who may move
    memberships; no names). Staff move it with the reason "reinstated"; nothing is reinstated automatically.
  - Reports read `requirement_reminders` and `requirement_sanctions` (and relations from people and rules); the roles
    that view statuses view these. The demo runs the consequences once without sending anything.
- **Reason:** #75, 2026-11-28, following D-0036, D-0041, D-0042 and D-0062. Days after the deadline fit rolling and
  fixed cycles alike; the rows that record each reminder and sanction make the nightly job safe to run again and
  keep staff decisions final. Taking people who comply out of a waiting batch avoids suspending someone who has
  already done what was asked. Open for the owner to overrule.
- **Status:** accepted by the owner, 2026-11-28.

## D-0169: Letters and certificates

- **Decision:**
  - **Module:** a core module `open_ams.documents`, above requirements and below billing and events in the layers
    contract (it reads memberships and requirement statuses). It keeps two registries: **document kinds**
    (`register_kind(DocumentKind(key, label, template, offers, ...))`; `offers(person, day)` lists what the person
    may get, each with a key and the data the template prints) and **good-standing checks**
    (`register_standing_check(StandingCheck(key, label, check))`; `check(person, day)` returns a reason or `None`).
    Billing adds "no overdue balance" in v0.3 and layers add their own checks and kinds the same way.
  - **Good standing (v0.2):** an active membership with this association and no overdue requirement status.
  - **Core kinds:** letter of good standing (offered only in good standing; otherwise the portal shows the
    reasons), membership certificate (one per active membership with this association), requirement completion
    certificate (one per met cycle; the latest met cycle of each rule is the current one, and batches issue only
    current ones).
  - **Issuing:** `service.issue` renders the kind's HTML template with WeasyPrint and stores the PDF as issued
    (`issued/<random>.pdf` under MEDIA_ROOT, served only by permission-checked views). The same kind, offer and person
    on the same day gives back the copy already issued, so repeated clicks make no new codes. A document is never
    edited: staff **withdraw** it with a reason (`documents.withdraw_document`) and issue a new one. The record keeps
    the name and title as printed. No notification is sent when a document is issued.
  - **Check codes:** 12 random characters from a 31-character alphabet without look-alikes (about 10^18 codes), printed
    as `XXXX-XXXX-XXXX` with the check address in the page footer. The **public check page** (`/check/` and
    `/check/<code>/`, no login) shows only the name on the document, its kind, the date it was issued and whether it
    is valid or withdrawn (not the reason); it sends `noindex` and `no-store`. No rate limit: the codes are too many to
    guess.
  - **Batches:** staff choose a kind and membership types; a background job issues the current offers to every
    person with an active membership of those types with this association, within what the requester may see
    (D-0106), counts those skipped (for a letter: not in good standing) and combines all PDFs into one file (pypdf)
    to print.
  - **Templates:** HTML files in `documents/templates/documents/pdf/`; an install overrides them through its template
    directories. Staff-editable templates are not built yet. Templates fetch nothing (images, fonts or styles from
    other sites are refused). Paper size from `OPEN_AMS_PAPER_SIZE` (`letter`, the default; `a4`; `legal`).
  - **Permissions:** the executive and membership roles view, issue and withdraw documents and request batches; the
    education role views, issues and requests batches; accounting and read-only staff view them. A member sees their
    own documents (scope `own_documents`) and gets them in the portal ("My documents").
  - **Image:** the final stage installs Pango, HarfBuzz (subset) and the DejaVu fonts from Debian (D-0023, D-0145);
    the Compose smoke test makes a PDF in the web container.
  - `memberships.0001_initial` now names its dependency on `groups.0001_initial`, which creates the `btree_gist`
    extension its exclusion constraint needs; a new app changed the migration order and exposed the missing link.
- **Reason:** #76, 2026-11-28, following D-0023, D-0043 and D-0099. Storing the PDF as issued means what the check
  page confirms is what the member received, and withdrawal keeps the record a later dispute asks for. Registries
  keep billing and layers out of the documents module. Running batches as a job keeps large runs off the web
  process. Open for the owner to overrule.
- **Status:** accepted by the owner, 2026-11-28.

## D-0170: Saved lists and bulk actions

- **Decision:**
  - **Filter language:** `open_ams.reporting.filters`, used by saved lists now and by the report builder (#78). A
    definition is `{"version": 1, "filter": {"all" | "any": [condition or group, ...]}}`; a condition is
    `{"field", "op", "value"}` on a catalogue field path. Operators follow the field's type (text, choice, number,
    date, yes/no; `empty` for all). Groups nest up to 4 deep, with at most 100 conditions. `normalize` checks a
    definition and gives it canonical keys and values; `apply` compiles it to the ORM. A condition across a relation to
    several rows holds when one related row matches, and the conditions of one group on the same relation are checked
    against the same related row ("an active membership of type Regular", not "an active one and a Regular one").
    Date-times compare by day in the association's time zone.
  - **Relative dates:** `{"relative": key, "arg": ...}` resolves to a range of days on the day the filter runs: today,
    the last or next N days, this or last month, this or last calendar year; memberships registers "this membership
    year" (types with a fixed renewal date) and requirements "the current cycle" (rules with fixed cycles; rolling
    cycles differ per person). Others register with `register_relative_date`.
  - **Module:** `open_ams.lists`, a new top layer above billing, events and accounting (it reads groups and
    memberships and prepares membership batches). Tags (`Tag`, a code list, and `PersonTag`) live here; filters reach
    them through the people relation `tags` and the source `person_tags`.
  - **Reading:** every list runs with the reader's permissions: `scoped` rows of its source, columns they may not see
    left out, and a list that filters on a field they may not see is refused with a message (its rows would tell them
    something about the field). A shared list therefore shows each reader their own view, never the owner's.
  - **Static lists** keep the primary keys of the rows found when saved (or taken again) and show those rows with
    today's values, within the reader's scope. A merge moves kept rows and tags to the surviving person.
  - **Sharing:** private, chosen roles or all staff; only the owner (or a superuser) changes or deletes a list.
    Folders are one global set of names.
  - **Editor:** a plain form that works without JavaScript (buttons add conditions, groups and columns); a small
    static script redraws it when a field or operator changes. It offers one level of groups; deeper groups from
    other tools are flattened when edited.
  - **Exports:** CSV (UTF-8 with a byte-order mark; text starting with `=`, `+`, `-` or `@` gets a leading `'`) and
    Excel; each is an access record (`export_csv`, `export_xlsx`, target `list:<id>`) and a log line with counts.
    Needs `lists.export_savedlist` (every starter role but read-only).
  - **Bulk actions** (`register_action`): add to a group (people already holding that position on any of the days
    are left out), add a tag (optionally a new one) and remove a tag, and prepare a membership batch (from a people
    list: their memberships with this association, optionally of chosen types). Each shows its description and the
    row count and runs only when staff confirm; the rows are found again when it runs. The membership action never
    moves a membership: staff confirm the batch on its own screen (D-0036, D-0041). Each run is recorded
    (`BulkActionRun`: list, action, rows, changed, who; no names).
  - **Permissions:** every starter role makes and sees lists; executive and membership tag people; read-only staff do
    not export.
  - Small sends and the list sync (D-0065) are not part of this.
- **Reason:** #77, 2026-11-28, following D-0036, D-0070, D-0071 and D-0106. One filter language keeps lists and
  reports in step. Running with the reader's permissions keeps sharing from leaking fields or rows. A confirm step
  with a count matches how batches already work. Open for the owner to overrule.
- **Status:** accepted by the owner, 2026-11-28.

## D-0171: The report builder

- **Decision:**
  - **Module:** `open_ams.reports`, a new top layer above `open_ams.lists` (it starts reports from saved lists and
    keeps drill-down rows as static lists). Reports use the lists' global folders. Models: `Report` (tracked, so edits
    are kept in history), `Favourite` and `ReportRun` (every run: who, mode, output, state, row count, no names).
  - **Definition, version 1** (`open_ams.reports.definition`): `source`; `shape` (`list` or `summary`); `saved_list`
    (start from its rows) and `filter` (the D-0170 language, where a value can be `{"param": KEY}`); `columns`
    (`field`, `label`; up to 30; for a summary they are the drill-down's columns); `groups` (`field`, `by`: `value`,
    or `day`, `month` or `year` for dates; up to 3); `summaries` (`count`, `count_distinct`, `sum`, `avg`, `min`,
    `max`; up to 10); `totals` (`subtotals`, `grand_total`); `sort` (`by` column, group or summary and an `index`; up
    to 3); `limit`; `parameters` (`key`, `label`, `default`; up to 10; each stands for one kind of value, found from
    where it is used); `as_of` (a date, a relative date or `{"param": KEY}`). `normalize` checks it and gives the
    canonical form; `migrate` will upgrade older versions. No column formats beyond a label for now.
  - **Relations:** a field can be grouped on when it is a date, a choice, yes/no or marked `groupable`; a summary may
    follow one chain of relations to several rows, and then sums and averages of fields outside it are refused (they
    would count a row once per related row).
  - **Permissions:** saving refuses every field the maker may not see. A run uses the reader's permissions: columns
    they may not see are left out (and counted on screen); a filter, grouping or summary on such a field refuses the
    run. A saved list the reader may not see refuses it too. Needs `reports.view_report`; making, changing and
    deleting their own reports needs the add, change and delete permissions; `reports.export_report` for exports
    (every starter role but read-only).
  - **As of a date:** rows whose first dated field is on or before the day and whose second (when there is one) is
    empty or on or after it; a relative date uses the last day of its range. Fields without `dated` are marked
    "current value only" in the field tree.
  - **Totals** cover every row found, even when a limit cuts the rows shown.
  - **Running:** ORM querysets under `SET LOCAL statement_timeout`. A report runs on the page when it has at most
    `OPEN_AMS_REPORT_INLINE_ROWS` rows (5,000) and takes at most `OPEN_AMS_REPORT_TIMEOUT` seconds (15); otherwise it
    is queued as a background job (`OPEN_AMS_REPORT_JOB_TIMEOUT`, 300 s; at most `OPEN_AMS_REPORT_MAX_ROWS`, 100,000
    rows), its result kept as gzip JSON for `OPEN_AMS_REPORT_KEEP_DAYS` (7) and seen only by the person who ran it,
    who gets a `reports.ready` message with a link. Paging a report runs it again; every run is a `ReportRun` and a
    log line with IDs and counts. The editor's preview is not logged.
  - **Outputs:** screen (paged), CSV (as lists: byte-order mark, formulas defused), Excel (bold headings and totals,
    number formats) and PDF (`reports/pdf/report.html`, the D-0043 way). An export runs the report again, or reads a
    kept background result; each is an access record (`export_csv`, `export_xlsx`, `export_pdf`, target
    `report-run:<id>`).
  - **Drill-down:** a number in a summary links to the rows behind it, with the report's columns (or the groupings'
    fields); they can be kept as a static saved list.
  - **Sharing and copies:** as saved lists (private, roles, all staff; only the owner changes or deletes). Anyone who
    may add reports can copy one they can see into a private copy of their own. Favourites per user, first on the
    index.
  - **Upgrade check:** `migrate` (post-migrate) and `manage.py check_reports` check every definition and keep the
    reason on `Report.problem`; such a report does not run, and its owner sees it in "Needs attention"
    (`invalid_reports`).
  - **Editor:** one page in numbered steps that works without JavaScript; the field tree has a search box
    (`reports/editor.js`) and buttons to add a field as a column, condition, grouping or total; htmx redraws the
    preview (first 20 rows) when the form changes.
  - No catalogue source for reports or runs yet. Cross-tabs, charts, scheduled reports, JSON output and published
    reports (#80), standard reports and the dashboard (#81) come later.
- **Reason:** #78, 2026-11-28, following D-0070, D-0072, D-0081 and D-0170. Reusing the filter language and the
  reader's-permission model keeps reports and lists in step and keeps sharing from leaking fields. Thresholds as
  settings let a bigger install move them. Open for the owner to overrule.
- **Status:** accepted by the owner, 2026-11-28.

## D-0172: The first API endpoints and API client tokens

- **Decision:**
  - **Framework: Django Ninja** (with pydantic). A prototype of one endpoint (people, with a bearer token) in both:
    Ninja took 21 lines and put the token scheme in the OpenAPI document by itself; Django REST Framework took 31,
    needed drf-spectacular for OpenAPI and an extension class to describe the token, and its auth class had to live
    in its own module to avoid a circular import. Ninja's docs page is off (`docs_url=None`): it loads scripts from a
    CDN that the Content Security Policy blocks (D-0143). The document is at `/api/v1/openapi.json`.
  - **Module:** `open_ams.api`, a new top layer above `open_ams.reports`. Models `ApiClient` (tracked, never the
    hash) and `ApiCall`.
  - **Tokens:** `oams_<8 hex prefix>_<43 characters, 256 bits>`. Only the prefix and a SHA-256 hash of the whole
    token are stored (the secret is random, so no slow password hash on every call); compared in constant time;
    shown once on the page that makes it (`Cache-Control: no-store`). Lost: revoke and make a new client. Optional
    expiry (start of a UTC day); revoking is final.
  - **Access per resource:** modules register API resources (`open_ams.api.resources.register_resource`) with the
    model permissions read and write need; a client's `access` maps a resource to `read` or `write`, and gives it
    those permissions. People and memberships are read-only for now; write comes with the first write endpoint.
  - **Field policy:** API clients see a field only when its rule lists `Actor.API_CLIENT` (as before, D-0106); the
    people and memberships modules now list it on the fields the endpoints return. Sensitive fields need
    `view_sensitive`, which a token never has, so birth dates never leave through the API. Fields a client may not
    see are left out of each record, not sent as null.
  - **Record scopes:** a client may be limited to record scopes that list `Actor.API_CLIENT`; as for roles, a
    scope limits only its own source (a client limited on people still reads every membership unless a membership
    scope is chosen too). New scopes: `current_members` (people with an active or provisional membership of this
    association) and `current_memberships`.
  - **Endpoints:** `GET /api/v1/people/` and `/people/{uuid}/` (with email addresses, phones and addresses);
    `GET /api/v1/memberships/` and `/memberships/{uuid}/` (filter by person, status, `updated_since`). Paging by
    `limit` (up to 200) and `offset`, in record order, with a total `count`. A merged person's UUID answers 301 to the
    person kept.
  - **Rate limit:** calls per minute per client (`OPEN_AMS_API_RATE_LIMIT`, 60, changeable per client), counted from
    the call log over the last minute (calls refused for the limit do not count); over it, 429 with
    `Retry-After: 60`. No cache or Redis needed.
  - **Call log:** middleware writes an `ApiCall` for every request under `/api/` (client, method, route pattern,
    status, milliseconds), also for missing or refused tokens; never the path, so no UUIDs or query values
    (D-0099). Kept `OPEN_AMS_RETENTION_API_CALLS_DAYS` (365, D-0108). The client ID also goes on the access line.
  - **Staff screens:** Settings, "API clients": list (state, last call, calls in the last day), new client, a
    client's settings and latest 50 calls, revoke. `api.view_apiclient`, `add_apiclient`, `change_apiclient`; the
    executive starter role holds them.
  - Not yet: read-only access to named published reports (#80), OAuth client credentials (when a partner needs
    them), write endpoints.
- **Reason:** #79, 2026-11-28, following D-0018, D-0099, D-0106, D-0107 and D-0108. Counting the call log keeps the
  rate limit exact across workers without new infrastructure. Open for the owner to overrule.
- **Status:** accepted by the owner, 2026-11-28.

## D-0173: JSON output and published reports

- **Decision:**
  - **JSON layout, version 1** (`open_ams.reporting.output`): a document `{"format": "open-ams.report", "version": 1,
    "meta": {...}, "columns": [...], "rows": [...]}`, plus `subtotals` and `total` for summary reports. `meta` holds
    the name, source, shape, run ID, run time, as-of date, parameters, row count and the association's time zone.
    Each column has a `key` (the catalogue field key; group, summary and repeated keys made unique with `~2`), label,
    type, role (`column`, `group` or `summary`) and, for choice fields, its `choices` (code to label). Rows are
    objects keyed by column key. Choices are given as codes, money and decimals as strings, dates as `YYYY-MM-DD`,
    times in UTC as `YYYY-MM-DDTHH:MM:SSZ`. NDJSON is the same: the document without rows on the first line, then
    `{"row": {...}}` per line. Staff export JSON and NDJSON from reports, runs and saved lists (each an access
    record); a saved list streams.
  - **Where it lives:** publications, runs, webhook targets and deliveries are models in `open_ams.reports`
    (`Publication`, `PublishedRun`, `WebhookTarget`, `WebhookDelivery`); the API routes are in `open_ams.api`
    (`api/reports.py`), which sits above reports. A client's report scopes are a many-to-many
    `ApiClient.published_reports`: a client reads only the publications named on it, alongside any resource access.
  - **Who publishes:** new permission `reports.publish_report`, held by the executive starter role only (a
    publication sends data out under the publisher's name). Staff screens: Reports, "Published reports".
  - **Routes:** `GET /api/v1/reports/` (the client's publications); `GET <key>/latest.<fmt>` (json, ndjson, csv,
    xlsx, pdf); `POST <key>/run` (`202`, `Location`); `GET <key>/runs/<uuid>/` (state and links) and
    `<key>/runs/<uuid>.<fmt>` (`409` until it has finished, `410` once pruned); the secret URL
    `<key>/s/<secret>/latest.<fmt>`. Unknown or malformed parameters answer `422`; a stopped feed `503`.
  - **Refresh:** a result younger than the publication's maximum age (60 minutes unless changed) is served at once.
    An older one is run again at once if it fits the staff screen's limits (`REPORT_INLINE_ROWS`,
    `REPORT_TIMEOUT`); if not, the old result is served with `X-Open-AMS-Stale: 1` and a background run queued, or
    `202` when there is no result yet. A transaction-level PostgreSQL advisory lock per publication and parameter set
    makes concurrent fetches share one run, and a partial unique constraint allows one waiting or running background
    run per publication and parameters. Each answer carries `ETag` (run and format; `If-None-Match` gives `304`),
    `Last-Modified`, `Cache-Control: private, max-age=<seconds left>` and `X-Open-AMS-Run`.
  - **Results:** each run's result is stored once (gzipped JSON of the engine's result) and every format is rendered
    from it, so all formats of one run agree.
  - **Publisher's permissions:** each run is checked first: the publisher is active, still holds
    `publish_report`, can still open the report or list, its fields still compile under their field policy, and no
    column of a list is hidden from them. If any fails, the publication stops (`stopped_at`, a reason without
    names), fetches answer `503`, and it shows in "Needs attention" ("Stopped published reports") until someone with
    the permission takes it over and it runs with their permissions. The client's own field policy and record scopes
    play no part.
  - **Secret URLs:** a 43-character random token, only when every field the report or list uses (columns, groups,
    filter, sort) is marked `personal=False`. Checked when it is made and again on every fetch, so a later edit that
    adds a personal field turns it off (404). Stored plain so staff can copy it again; compared in constant time;
    reset or removed on the publication's page. No token, so no rate limit for now.
  - **Webhooks:** https targets only (http while `DEBUG`). One delivery per target and run (`Idempotency-Key`: the
    run's UUID); body with event, publication, run, metadata and links to each format, and the JSON document itself
    when the target asks for it and it is under `OPEN_AMS_REPORT_WEBHOOK_BODY_LIMIT` (256 KiB).
    `X-Open-AMS-Signature: t=<unix time>,v1=<hex HMAC-SHA256 of "<t>.<body>">` with the target's secret. Sent with
    the standard library (no new dependency), 10-second timeout. A non-2xx answer or an error is tried again after
    1, 5, 30, 120 and 360 minutes (a per-minute schedule picks up due deliveries), then the delivery fails and shows
    in "Needs attention" ("Failed report webhooks"), where staff can try it again.
  - **Retention (D-0108):** each publication keeps its last `keep_runs` finished runs or those of the last
    `keep_days`, whichever keeps more (defaults `OPEN_AMS_REPORT_PUBLISHED_KEEP_RUNS` 20 and
    `OPEN_AMS_REPORT_PUBLISHED_KEEP_DAYS` 90, changeable per publication); runs waiting or running are never pruned.
  - Not yet: scheduled runs, delta outputs, writing runs to storage, a rate limit on secret URLs.
- **Reason:** #80, 2026-11-28, following D-0062, D-0069, D-0080, D-0081, D-0107 and D-0108. Keeping publications in
  the reports module keeps the permission checks next to the engine; the stored result rendered per format keeps
  every format of one run identical. Open for the owner to overrule.
- **Status:** accepted by the owner, 2026-11-28.

## D-0174: Standard reports

- **Decision:**
  - **Where they are defined:** a registry in `open_ams.reports.standard`: `StandardReport(key, name, description,
    definition, order)` added with `register_standard`. The core modules' standard reports are defined in that
    file (the reports module sits above them, so it may name their catalogue fields); a layer registers its own from
    its `AppConfig.ready`. Each definition is an ordinary report definition (version 1), so it is checked like any
    other and staff see how it is built in the editor.
  - **How they reach staff:** after every `migrate`, before the upgrade check, each registered standard report is
    written as a `Report` with `standard_key` set (unique), shared with all staff, no owner, in a folder named
    "Standard reports" (made once, in the install's language), and its name, description and definition are brought
    up to the code's. Labels are written in the active language at that time.
  - **Read-only:** nobody changes or deletes a standard report, superusers included (`may_change` is false). "Make a
    copy" gives a private copy in no folder, which is the staff member's own. Standard reports can be favourites,
    exported and published like any report.
  - **When one goes away:** a standard report whose registration is gone (a layer turned off) is kept; the upgrade
    check marks it when it no longer fits. A definition that does not fit is written with its problem rather than
    failing `migrate`.
  - **The first ten (v0.2):** membership: active roster, joins by date range, drops and terminations (applied moves
    to lapsed, terminated or resigned, with the reason), members by status and type, renewal status (memberships in
    force whose latest term ends within 90 days unless changed); requirements: status by rule, non-compliant list
    (due or overdue), credentials expiring, letters in batch; groups: committee rosters (as of a day, today unless
    changed). Date ranges are parameters with relative defaults (this year, today, the next 90 days). "By office"
    waits for offices (session 8, REALTOR® layer); financial, education and communications reports come with
    their modules (v0.3, v0.4).
- **Reason:** #81, 2026-11-28, following D-0072, D-0074 and D-0171. Shipping them as ordinary rows lets every
  screen, export, favourite and publication work on them unchanged, and the builder has to express each one.
  Keeping them read-only means an upgrade can bring them up to date without losing anyone's changes. Open for the
  owner to overrule.
- **Status:** accepted by the owner, 2026-11-28.

## D-0175: Staff dashboard

- **Decision:**
  - **Where:** the staff home page is the Wagtail admin home; the dashboard is one panel on it (Wagtail's own panels
    stay below). The work queue's counts, a panel of their own until now (D-0163), become one of its tiles.
  - **Tiles:** a registry in `open_ams.reports.dashboard`: `Tile(key, label, ...)` added with `register_tile`; a
    layer registers its own from its `AppConfig.ready`. A report tile names a standard report (D-0174) and shows
    either the number of rows it finds today (`show="count"`, linked to the report) or a summary report's first 12
    rows with each number linked to the rows behind it (`show="table"`). With `compare=True` a count tile also shows
    the count on the same day last year: the report is prepared with "today" a year back, so every relative date in
    it ("this year", "today") moves too. A tile of its own gives a template, a `context(request)` and a
    `shown(user)` check.
  - **The core's tiles (v0.2):** needs attention (open counts by kind), members by status and type, joins this year,
    drops this year and renewals this year (each against the same day last year), requirements at risk (the
    non-compliant list's count), the user's favourite reports. "This year" is the calendar year, the reports'
    default. Money, events and own tasks come with their modules (v0.3, v0.4).
  - **Renewals:** a new standard report, "Renewals by date range" (terms granted as renewals, by the day they were
    recorded), so this year's progress compares with last year's at the same date; the catalogue gains
    `membership_terms.created_at` ("recorded") for it.
  - **Each user's own:** one `DashboardLayout` row per user holds the order, the hidden tiles and the reports they
    added (any report they can see, from the arrange screen or "Add to dashboard" on a report). A registered tile the
    user has not placed shows after their own order, so a new tile reaches everyone until they hide it. "Back to the
    standard tiles" removes the row.
  - **Permissions and cost:** tiles run with the reader's permissions like the reports they show; a tile whose report
    the reader may not see, or whose rows they may not see at all, is left out of their dashboard. Tiles are not
    logged as report runs. Each tile query stops after 3 seconds (`TILE_TIMEOUT`), and the tile then links to its
    report instead of holding up the page; tiles are computed on each visit, with no cache.
- **Reason:** #81, 2026-11-28, following D-0069, D-0072, D-0074 and D-0174. Building tiles from report definitions
  means a tile shows exactly what the report behind it shows, and staff reach the rows with one click. Moving
  "today" back a year compares like with like without a second set of definitions. Open for the owner to overrule.
- **Status:** accepted by the owner, 2026-11-28, with a caveat: "this year" meaning the calendar year is a
  stop-gap. An optional operating (fiscal) year, and whether the tiles and the reports' defaults follow it, comes in
  v0.2 under #99.

## D-0176: Reporting views for outside tools

- **Decision:**
  - **Off until turned on.** `manage.py reporting_views enable --role ROLE [--schema reporting] [--db-role NAME]`
    creates a schema of views and records it in `reports.ReportingSchema`; `refresh`, `list`, `columns` (markdown of
    every view and column) and `disable` (drops the schema; the database role stays) manage it. A schema name is
    `reporting` or starts with `reporting_`, so the command never touches the application's own tables.
  - **Built for one staff role.** The views hold what a staff member holding only that role would see: the catalogue
    fields the permission service shows them (sensitive fields only with the switch and the permission, D-0101) and
    the rows their record scopes allow (D-0106). A source they may see no field of has no view. A role whose scope
    needs a signed-in user (the members' "own record" scopes) is refused. For more fields, a second schema is built
    for a second staff role and granted to a second database role; the issue's "left out or put in separate views"
    is both.
  - **The database role.** The views are granted to a database role without login (`open_ams_<schema>` by default),
    which `enable` creates when the application's database user may, or names the SQL for the administrator. People's
    logins are made members of it. The views run with the application user's rights, so the reporting role has none
    on any table, and they are `security_barrier` views; `PUBLIC` has no right on the schema.
  - **Columns.** `_id` (the row's key), the field keys in catalogue order, each former key as a copy of its field
    (D-0070's deprecation rule applied to columns), and `_<relation>_id` for each link to one row, the `_id` of the
    target view. Links to several rows are left out (the other side has the key). Values are stored values: a choice
    column holds the code, times are UTC. Custom fields (D-0026) are not in the views yet. `_about` gives the layout
    version (1), the staff role and when it was built; `_columns` lists every column with its label, type, whether it
    is personal and the field it is a former name of; the same text is on the views as comments.
  - **Kept current without a manual step (D-0098).** Before every `migrate` the views are dropped (the schema and its
    grants stay), so no migration waits on a view using a column; after the last app's `post_migrate` they are built
    again. They are also rebuilt every night (03:20) and, through a job queued on commit, after the role's
    permissions or scopes change; when the role is deleted its views are dropped in the same transaction. A rebuild
    is one transaction, so outside tools see the old views or the new ones; a failed rebuild keeps the last good
    views, stores the error on the row (`reporting_views list`) and is logged.
- **Reason:** #82, 2026-11-28, following D-0070, D-0073, D-0098 and D-0106. Building the views from the permission
  service for a named staff role means there is no second set of rules for what outside tools may see. Rebuilding
  instead of migrating views keeps every migration free to change tables. The SQL is fixed at build time, so anything
  depending on today has to be a database expression; no catalogue field depends on today now. Open for the owner to
  overrule.
- **Status:** accepted by the owner, 2026-11-28.

## D-0177: The operating (fiscal) year

- **Decision:**
  - **One setting, in the environment.** `OPEN_AMS_OPERATING_YEAR_START` gives the day the operating year starts as
    `MM-DD` (default `01-01`, so nothing changes unless it is set); a day that no year has (`02-30`) is refused at
    start-up. `02-29` is allowed and falls on 28 February in other years, so the years still follow each other
    without a gap. It is a deploy setting like the time zone, not a screen: changing it moves every report that uses
    it, past years included, so it is changed on purpose, and the settings docstring and the install guide say so.
    `open_ams.years` reads it (`operating_year(day, back)`, `name`, `span`); D-0016's fiscal year start is this
    setting.
  - **Names and spans.** A year is named by the calendar year it starts in: `2026` when it is the calendar year,
    `2026–27` otherwise. Wherever "this year" is shown it carries its dates: the relative-date choices read "this
    operating year: 2026–27 (July 1, 2026 to June 30, 2027)", the dashboard tiles "Joins in 2026–27" with the dates
    under the count.
  - **Report filters: both kinds of year.** `this_year` and `last_year` stay calendar years (saved lists and reports
    using them keep their meaning); `this_operating_year` and `last_operating_year` are added. Making `this_year`
    follow the setting would have changed existing definitions silently.
  - **Standard reports and tiles follow the operating year.** The joins, drops, renewals and certificates-issued
    standard reports default "from" to `this_operating_year`; the dashboard tiles built on them follow. The "same day
    last year" comparison moves today back a year and resolves the operating year from there, so it compares the same
    part of the year before (29 February compares with 28 February).
  - **Terms and cycles: no new option.** A calendar membership type already renews on a set day and month (days 1 to
    28, D-0034), which is a fiscal-year term when set to the operating year's start; a fixed requirement cycle of 12
    months from a start date is an operating year. Both were checked with tests; neither reads the setting, so a
    type or rule can differ from the operating year when the association wants that.
  - **Money (v0.3)** uses the same setting for billing and reporting periods (D-0016) instead of adding its own.
- **Reason:** #99, 2026-11-28, following D-0016, D-0072, D-0174 and the owner's caveat on D-0175. One setting with
  the calendar year as default changes nothing for associations that do not need it; adding operating-year dates next
  to the calendar ones keeps every saved definition meaning what it meant. Open for the owner to overrule.
- **Status:** accepted (owner).

## D-0178: Website and directory milestone

- **Decision:** The optional website module and the member directory (D-0076) with theme settings (D-0077) get their
  own milestone, **v0.3 Website and directory**, which goes next after v0.2. The milestones after it move up one
  number: v0.4 money (still started only when the accountant's review is in), v0.5 events and communications (adds
  event pages to the website), v0.6 the REALTOR® layer (adds Find a REALTOR® to the directory), then v1.0. If the
  accountant is late when v0.3 ends, the layer's work that needs no money goes next, as in D-0111. The first-release
  scope is settled in #105 before the milestone's child issues are written (D-0112). Supersedes the order in D-0111
  after v0.2; decisions written before this one keep the old numbers (their "v0.3" is money, now v0.4).
- **Reason:** Owner, 2026-11-28, on #105: the website was decided in session 7 but no milestone carried it, and
  the events and REALTOR® milestones build on it; it needs no money, so it does not wait for the accountant.
  Renumbering rather than an unnumbered milestone keeps the version order matching the build order; Claude's choice,
  open for the owner to overrule.
- **Status:** accepted (owner); renumbering accepted by the owner, 2026-11-29 (since D-0184 the REALTOR® layer is v0.7).

## D-0179: A mail catcher for demo and test installs

- **Decision:**
  - **Mailpit behind a `demo` Compose profile.** `deploy/compose/` gets a `mailpit` service (`axllent/mailpit`,
    pinned by version) that runs only with `COMPOSE_PROFILES` including `demo`. The app sends to it over plain SMTP
    (`EMAIL_HOST=mailpit`, port 1025) with the ordinary `smtp` backend: no app code knows about it. It keeps every
    message (the last 5,000, across restarts, in its own volume) and sends none on unless told to. It is for demo and
    test installs on invented data only; the install guide says never to use it for real members.
  - **The inbox is never public.** It holds login codes, so whoever opens it can log in as anyone. Its port is
    published on the server's loopback (`127.0.0.1:8025`) and read through an SSH tunnel; Caddy does not route to
    it; Mailpit refuses other `Host` headers (DNS rebinding). A password-protected host name through Caddy could
    follow if wanted.
  - **Real delivery for chosen addresses is an option, in its own file.** An optional `mailpit.env`, read only by
    the `mailpit` service, can relay messages for addresses matching a regular expression (the owner's own) to a
    real SMTP server, with an override sender because real servers refuse `noreply@demo.invalid`; relayed messages
    stay in the inbox too. Forwarding a copy of everything is shown as the other choice. Relay credentials stay out
    of `.env`, so the app containers never see them.
  - **The smoke test runs the demo profile.** `tools/compose-smoke.sh` sends through Mailpit and checks the inbox and
    the relay (to a second Mailpit standing in for a real server), so CI covers both on every pull request.
- **Reason:** #104, 2026-11-28: demo logins have no password and `example.org` addresses, so a demo install needs a
  mail catcher to be usable, and the test server of #109 uses it. The owner asked that forwarding to their real
  address be possible for some messages. Relay by recipient (rather than forwarding everything) was Claude's choice,
  as after `demo_data` the nightly reminders alone would flood a real mailbox; open for the owner to overrule.
- **Status:** accepted by the owner, 2026-11-29.

## D-0180: Going public now

- **Decision:** Supersedes D-0115 and the name check of D-0013. The repository goes public now, ahead of the v0.1.0
  tag (#114), so the test instance of #109 can use public release images. There is no trademark search first: the
  owner sees no trademark issue with the name open-ams, and the project can be renamed later if it has to be. NAR
  legal's answer about the marks no longer gates going public (D-0182). On the day: turn on private vulnerability
  reporting (D-0143), make the two GHCR packages public, delete the `test-*` trial tags, then tag v0.1.0, which signs
  keyless (D-0147).
- **Reason:** Owner, 2026-11-28 (#114). A public repository removes the registry token from the test server and the
  EKS trial, lets release tags run, and makes the install guide's download line work as written.

## D-0181: No history rewrite

- **Decision:** Supersedes the history clean-up in D-0127. The source material (`crm_research.pdf`,
  `M1_Schema_Complete.md`, `m1_schema.json`, `LICENSES/LicenseRef-source-material.txt`) stays in git history; the
  files stay out of the current tree. No rewrite, no force-push, commit IDs unchanged. Issues and pull requests go
  public as written. Release tags no longer wait on a rewrite: `release.yml` refuses them only while the repository
  is private, because keyless signing needs a public repository (D-0147).
- **Reason:** Owner, 2026-11-28 (#114): the material in history and the issue notes are fine to be public.

## D-0182: Writing the REALTOR® mark

- **Decision:** Supersedes D-0092 in part ("only in the layer" and asking NAR legal before going public). REALTOR® is
  used wherever the project needs it, not only in the layer. In prose (documentation, the README, help text, message
  text) it is always written in capitals with the registered mark: REALTOR®, REALTORS®, Find a REALTOR®. In code
  (identifiers, module and package names such as `open_ams_realtor`, settings) and in interface labels the ® may be
  left out. The project's name and logo still do not use the mark (D-0092). Any other question about the marks (NAR's
  Membership Marks Manual, asking NAR legal) waits for the REALTOR® layer work (v0.6, D-0178).
- **Reason:** Owner, 2026-11-28 (#114).

## D-0183: Mission and principles

- **Decision:** open-ams seeks to be a free alternative to the systems associations are often locked into. Its
  principles:
  - **Staff first.** Every decision is made on the basis of what works best for the staff using the application
    (as D-0008 already ranks users).
  - **Use what works.** Wherever possible open-ams is a thin layer over more capable, specialized applications and
    keeps their actions tied together: accounting is done in QuickBooks, emails are sent with Mailchimp, and so on
    (D-0006, D-0010, D-0062, D-0065).
  - **Customize as needed.** The system is easily adapted to the organization's needs, and useful changes are easy
    to share and put in place (layers and extension points D-0025, custom fields D-0026, code lists D-0033, theming
    D-0077).
  - **Reduce complexity.** Use the simplest solution that works, and make it the default (D-0020: PostgreSQL is the
    only required service).
  - **Remember what works and repeat it.** Associations run on annual schedules, and the system does too: processes
    are repeatable and re-runnable (the operating year D-0177; batches staff confirm, D-0041, D-0051).
  - **On a technical level, above all, interoperability.** The association's data and every important record are
    reachable, and can be transformed, through standard APIs (D-0018, D-0080, D-0081, D-0176). The system is open to
    development and instrumented for it from the start (D-0099, the demo data, the dev aids of #112).
- **How they are used:** a design choice the decisions leave open is settled by these principles, and the reason in a
  decision, issue or pull request may name the principle it follows. A later decision that goes against one says so
  and why. Gaps they show in the plan are listed in
  [`plan/03-product.md`](plan/03-product.md) ("Mission and principles").
- **Reason:** Owner, 2026-11-29: the project's purpose and principles written down, to be incorporated as project
  decisions. Most of them restate choices already made; they now apply to every later choice too.

## D-0184: Integrations milestone

- **Decision:** A new milestone, **Integrations**, after v0.5 and before the REALTOR® layer (its number is given when
  the owner accepts it; until then v0.6 stays the REALTOR® layer). Contents:
  - **Integration framework** (platform `open_ams.integrations`): a connection per provider (settings and secrets
    from the environment, as today; an on/off switch), a field mapping kept as data that staff can change, a log of
    every exchange, a "test connection" action, retries through `open_ams.jobs`, failures in "Needs attention"
    (D-0163). The adapter interfaces already decided (posting connector D-0046, gateways D-0052, delivery backends
    D-0062, list sync D-0065, credential adapters D-0165) sit on it.
  - **Outgoing event webhooks:** signed, retried POSTs when records change (person, membership, registration,
    payment), on the published-report webhook machinery (D-0081), so Zapier, Make or n8n need no work of ours.
  - **API coverage:** every core record readable through `/api/v1/` under the permission service, and writes where
    a service already owns the change (lifecycle, ledger).
  - **Full data export:** one staff action and command that exports all the association's data and files in a
    documented, versioned layout, so leaving open-ams is as easy as arriving.
  - **Pre-built integrations,** each an optional app, off by default, whose mapping and steps an association can
    change and share: QuickBooks Online (moved here from v1.0; the journal file export stays in v0.4, D-0046),
    Mailchimp and Constant Contact list sync (moved here from v0.5; v0.5 keeps the hand-off backend and the list-sync
    interface). Candidates for the owner to choose from, in suggested order: Zoom and Teams attendance (D-0060),
    Xero, SMS through Twilio (D-0067), address checks (USPS or Smarty), an LMS's completions as evidence.
  - Stays where it is: Stripe in v0.4 (money needs a gateway), email providers through django-anymail (already in
    the direct backend, D-0139), Google and Microsoft logins (D-0078), M1 in the REALTOR® layer (which uses the
    framework for its adapters).
- **Reason:** Owner, 2026-11-29: a potential milestone where common providers have optional, pre-built integration
  layers that can themselves be customized (D-0183, "use what works" and interoperability). Its contents beyond
  QuickBooks and Mailchimp, the framework pieces and its place in the order are Claude's proposal, open for the
  owner to overrule: the framework comes first so every adapter behaves the same way, and it sits after v0.5
  because QuickBooks Online needs the ledger (v0.4) and list sync needs the message records and topics (v0.5).
- **Status:** accepted by the owner, 2026-11-29 (contents and place as written). Numbered **v0.6**; the REALTOR®
  layer becomes v0.7 (numbering: Claude). Tracker #124.

## D-0185: Website and directory first-release scope

- **Decision:** The first-release scope of v0.3 (D-0178), from #105:
  - **One site per install.** Tested and documented for one public site; Wagtail's Sites stay underneath, so several
    sites (a foundation beside the association) can come later without a data change.
  - **Switch.** `open_ams.website` is always in `INSTALLED_APPS`, so its migrations run on every install;
    `OPEN_AMS_WEBSITE=1` routes page serving at `/`. Off: `/` redirects to `/portal/` and page editing is hidden.
  - **Pages.** Home, content page, section (landing) page, news index and post (with a feed). Blocks: rich text,
    image, call to action, embed, a people/committee list from a group, and a published-report block fetched on the
    server side (D-0081). Menus and footer as snippets.
  - **Forms** by Wagtail's form builder: submissions stored and exported, staff emailed through
    `open_ams.notifications`, an item in "Needs attention", a retention period per form. Spam: honeypot, minimum fill
    time and a per-IP rate limit; no captcha or other outside service (one can come as an integration, D-0184).
    Turning a submission into a person or an application waits; joining stays on the portal application.
  - **Members-only pages** by membership type or group through the permission service; a friendly page for those
    without access; a starter "Website editor" role with page rights and no member data (D-0106).
  - **Member directory:** off until staff turn it on, then members-only by default; staff choose the fields and may
    mark some public (only those reach the embeddable snippet); per-person opt-out (D-0076); a hook for layer searches.
  - **Moving in:** no page importer; pilots rebuild pages by hand, and redirects take a CSV of old URLs.
  - **Operations:** `Cache-Control` and a server-side cache for anonymous public pages, purged on publish, never for
    members-only or signed-in pages; a CDN documented, not required. Uploaded files on the volume by default or on
    S3-compatible storage by setting; backups cover media (D-0146).
  - **Claude's defaults (not asked):** fonts are system stacks or uploaded files, never an outside font service (CSP
    unchanged, D-0143); contrast pairs failing WCAG 2.2 AA are refused on save; images need alt text, Wagtail's
    accessibility checker is on for editors, and a heading-order check warns on save and blocks publishing; page
    search on PostgreSQL full text (D-0020); a demo site in `open_ams.demo`; the load test gains public pages.
  - **Child issues** #126 to #136, listed in [`plan/12-roadmap.md`](plan/12-roadmap.md) ("v0.3 child issues").
    Event pages stay with v0.5 (#35) and Find a REALTOR® with v0.7 (#36).
- **Reason:** Owner's answers on #105, 2026-11-29 (sites, switch, pages, forms, spam, directory, moving in, caching
  and storage, each the proposed option). The rest follows the principles of D-0183 (reduce complexity: no outside
  services by default; staff first: editors cannot publish inaccessible pages) and is Claude's, open for the owner to
  overrule.
- **Status:** accepted (owner's answers); Claude's defaults accepted by the owner, 2026-11-29.

## D-0186: Website page types, blocks, menus and the website visitor

- **Decision:** How #127 builds the page types and blocks of D-0185:
  - **A website visitor actor.** The permission service gains `Actor.VISITOR` and `visitor(user)`: anyone reading
    the public website, signed in or not. It holds no action permissions (a signed-in staff member reads public
    pages as a visitor too) and sees records only through scopes registered for it, like a member. Its field rules:
    a person's `name` only; a group's name, type and description; a term's position. Its scopes: `public_groups`
    (visibility public, not dissolved) and `public_group_terms` (current terms in those groups). Blocks that show
    records read through it, so a group made members-only drops off every page at once. A core migration widens
    the custom-field actor choices.
  - **People block:** a public group chosen in the editor (the choice list is the visitor scope); the page lists
    the names and positions of its current terms, the chair first; nothing when the group is no longer public.
  - **Published-report block:** only publications whose fields hold no personal data can be chosen or shown, the
    same rule as secret URLs (D-0081), with their default parameters. A page never runs a report while it waits:
    it shows the newest finished run and, when there is none or it is older than the publication's maximum age,
    starts a background run (`publishing.latest_for_website`). The rendered rows are kept in the cache per run for a
    day (a run never changes). A stopped publication, or one never run, shows nothing.
  - **Video embeds:** oEmbed providers are YouTube and Vimeo only (`WAGTAILEMBEDS_FINDERS`). The provider's HTML is
    never put on the page: the player address is taken out of it, checked against `WEBSITE_EMBED_FRAMES` (YouTube
    moved to its no-cookie host) and written into our own frame with a required title. A page holding a video sets
    `frame-src` to those two hosts; every other page keeps the policy of D-0143. This relaxes "pages call no other
    site" for pages with a video, and only for the players' frames; the staff policy allows the same frames for
    previews.
  - **Rich text** offers headings, bold, italic, lists, rules and links only: images and videos are blocks, so
    alt text and the embed checks always apply. An image block and a news post's image need alt text.
  - **Menus:** one snippet per place (main and footer, made empty by a migration), each a list of links to a page
    or an address. An empty main menu falls back to the home page's pages marked "show in menus". The member portal
    link is always in the header. The footer's contact details (address, phone, email, a note) are a setting.
  - **News:** ten posts a page (`?page=`), newest first; an Atom feed of the newest twenty at `feed/`.
  - **Rights:** the executive starter role may edit menus and the footer; read-only may view menus. Page rights
    and the "Website editor" role stay with #130. With the website off, the menus and footer screens are hidden.
- **Reason:** D-0185 asks for these blocks without saying how they stay inside D-0106 and D-0143. A visitor actor
  keeps "every permission check through the one service" true for public pages instead of a special case in a
  block. Never running a report inline keeps public pages fast and stops a busy page from becoming a load on the
  database. Writing our own frame from a checked address keeps provider scripts and markup off the page while
  letting associations show videos, which they asked for in #105. Claude's choices, open for the owner to overrule.
- **Status:** accepted by the owner, 2026-11-29.

## D-0187: Theme settings for the portal and the website

- **Decision:** How #128 carries out D-0077 within D-0143 and D-0185's defaults:
  - **One setting, in the portal.** `portal.ThemeSettings`, a Wagtail generic setting (one per install, D-0012)
    under **Settings → Theme**. It lives in `open_ams.portal`, below the website, so the portal keeps its theme with
    the website off; the website's header uses the same logo tag.
  - **What it holds:** a logo (with "show the name beside the logo"), a favicon (cut to 64 by 64 PNG), ten colours
    (brand, text on brand, text, quieter text, portal background, panel and website background, border, focus,
    error, success) with the shipped defaults, and a text font and a heading font.
  - **Applied as CSS custom properties** from a stylesheet the app writes, `/theme/theme.css`, linked after
    `portal.css` and `website.css` and setting both `--portal-*` and `--site-*`. Its address carries the theme's
    version (the last save), so it is cached for a year and changes take effect at once. No build step, no inline
    style, so the Content Security Policy is unchanged.
  - **Fonts:** a choice of five stacks of fonts already on devices, or an uploaded WOFF2 or WOFF file of up to
    2 MB, recognised by its first bytes, not its name. Uploaded fonts are served by the app from `/theme/fonts/`
    (not by the proxy, not from the storage's own address), so `font-src 'self'` holds whatever the file storage.
  - **Contrast:** every pair of theme colours the stylesheets put together is checked on save, 4.5:1 for text and
    3:1 for the focus outline (WCAG 2.2 AA 1.4.3, 1.4.11); a failing pair is refused on the colour in front, with
    the ratio (rounded down, so a failing pair never shows as the minimum) and where the pair is used. The border
    colour is not checked: form field edges use the quieter text colour, which is.
  - **Logo:** its alt text is empty and the site name stays in the header as text (hidden visually when "show the
    name" is off), so screen readers read the name once and staff need not write alt text for it.
  - **Rights:** the executive starter role changes the theme; the "Website editor" role (#130) may get it too.
  - **Template overrides:** `OPEN_AMS_TEMPLATES_DIR` names a directory searched before the apps' templates. The
    templates safe to override, with their context and blocks, are listed in `docs/theming.md`; changes to them go
    in the release notes. Email and letter templates stay with their own staff screens.
  - **Not in it:** the staff shell's look (Wagtail admin branding) and the demo (it keeps the default look).
- **Reason:** D-0077 asks for settings applied as custom properties and a contrast check; D-0185 keeps fonts on the
  install and the CSP unchanged. A stylesheet written by the app is the only way to set custom properties without
  inline styles. Serving fonts through the app keeps them same-origin when S3 storage comes. Claude's choices, open
  for the owner to overrule.
- **Status:** accepted by the owner, 2026-11-29.

## D-0188: Redirects, sitemap, robots.txt, sharing tags and page search

- **Decision:** How #129 carries out D-0185's "moving in" and Claude's default of page search on PostgreSQL full text:
  - **Redirects** are Wagtail's own (`wagtail.contrib.redirects`) under **Settings → Redirects**, with its import of
    CSV, TSV or XLSX files: one column of old addresses (a full address or a path; only the path is kept) and one of
    new addresses. The new address is written in full (`https://…`) or chosen as a page by hand; rows that fail are
    listed after the import. Moving a page or changing its slug leaves a redirect (Wagtail's default). Redirects
    answer only while the website is on (`open_ams.website.middleware.Redirects`), and the screen is hidden while it
    is off, like the other page screens. No page matching of imported addresses: a page that moves later leaves its
    own redirect, so a chain still arrives.
  - **Sitemap** at `/sitemap.xml`: the live pages of the site with no view restriction at all (Wagtail's `public()`),
    so members-only pages are never listed.
  - **robots.txt** from a website setting, **Settings → Search engines** (`website.SearchEngineSettings`); the shipped
    text keeps search engines out of `/admin/`, `/accounts/`, `/api/`, `/portal/` and `/search/`; the sitemap's
    address is always added at the end.
  - **Head of every page:** the description, a canonical address (without the query string), Open Graph (type
    `article` for news posts, `website` otherwise) and a Twitter card. The image is the page's "image for sharing"
    (Promote tab; its alt text is the image's description), else a news post's own image (with its alt text), else
    the theme's logo (D-0187) with a small card. No separate fields for social titles: the SEO title and search
    description serve both.
  - **Absolute addresses** (sitemap, canonical, sharing) come from `OPEN_AMS_BASE_URL` when set, else the request,
    not from Wagtail's Site record, whose host name is `localhost` on an install nobody edited.
  - **Search** at `/search/`, a plain view rather than a page type, so it exists without editing: Wagtail's database
    backend (PostgreSQL full text, D-0020) over `open_ams.website.visibility.visible_pages(request)`: the site's live
    pages less those behind a restriction the request does not pass (login, groups, password). Members-only pages
    (#130) must be restrictions that hold there. Ten results a page, `noindex`, query cut to 200 characters. A
    "Search" link sits in the header.
  - **Rights:** the executive starter role edits redirects and the search engine setting; the "Website editor" role
    (#130) may get them too.
- **Reason:** D-0185 asks for redirects with a CSV import and page search on PostgreSQL; Wagtail already ships both
  (principle "use what works", D-0183), so the work is the switch, the rights and the members-only rule. Building
  absolute addresses from the base address keeps sitemaps and shared links right without staff editing the Site
  record. Claude's choices, open for the owner to overrule.
- **Status:** accepted by the owner, 2026-11-29.

## D-0189: Members-only pages and the website editor

- **Decision:** How #130 carries out D-0185's members-only pages and editor role:
  - **The rule** is a record, `website.MembersOnly`: a page (the pages below it are covered too), membership types
    and groups, edited under **Settings → Members-only pages** (hidden while the website is off, like the other
    page screens). Saving it makes a Wagtail view restriction of its own of the kind "any logged-in user"; deleting
    the rule removes it, and setting the page to public in the page explorer removes the rule. A page that already
    has a privacy setting of its own is refused until it is public. So Wagtail sends visitors who are not signed
    in to the one login page and back (D-0078), and leaves the page out of `public()`: the sitemap, section and
    news listings (D-0188) and, later, the public page cache (#132).
  - **Who is admitted**, asked of the permission service with the `member(user)` subject and the member's own
    scopes (`own_memberships`, `own_group_memberships`): a current membership (active or provisional) with this
    association of one of the chosen types, or a term in force today in one of the chosen groups. With no type and no
    group chosen, any current membership with this association admits. Memberships held by an organization the
    person belongs to do not count yet. A page under several rules (its own and those of pages above it) needs every
    one. No staff role lets anyone past: editors look at members-only pages through Wagtail's preview.
  - **Refused, signed in:** a friendly page (status 403, `noindex`, not cached) that names the membership types
    that would admit and the chosen groups the member may see (groups shown to members and their own), says
    "some of the association's groups" for the others, and links to the member portal and to applying.
  - **Caching:** any page behind a view restriction is answered with `Cache-Control: private`.
  - **Page search** (`visible_pages`) applies the rules as well as Wagtail's own check.
  - **Website editor:** a starter role holding the staff shell, the menus, footer, search engine and members-only
    settings, the redirects, and Wagtail's page rights (add, edit, publish, lock, unlock; not bulk delete) on the
    root page and image and document rights (add, edit, choose) on the root collection; no permission on people,
    memberships, groups or any member data. The executive role gets the same page, media and setting rights. Page
    and collection rights are installed by `open_ams.website.roles` after `migrate`, once each, recorded with the
    role's other grants, so one an association takes away is not put back. The read-only role may view the rules.
- **Reason:** standing on Wagtail's own restriction reuses its sign-in redirect, privacy marks in the explorer and
  `public()` everywhere pages are listed (principle "use what works", D-0183) while the membership check stays in
  the permission service (D-0106). No staff bypass keeps the rule one sentence long. Claude's choices, open for the
  owner to overrule.
- **Status:** accepted by the owner, 2026-11-29, with a caveat: staff will usually be given a comped membership of a
  type "Staff", and that is how they reach members-only pages (and other things limited to members), so the rules
  keep no staff bypass. The association creates the type; a rule that should admit staff lists it.

## D-0190: Website forms

- **Decision:** How #131 carries out D-0185's forms:
  - **Form pages** are Wagtail's form builder (`wagtail.contrib.forms`): a `website.FormPage` with fields editors
    add, an introduction, a thank-you text, the addresses to tell and a retention period. Submissions are Wagtail's
    own `FormSubmission` rows, listed, filtered, exported (CSV, XLSX) and deleted on Wagtail's **Forms** screen,
    hidden while the website is off. Submissions have no change history: it is kept forever (D-0108) and would
    outlive their retention.
  - **Telling staff:** each address in "email staff at" gets a `website.form_submitted` message through
    `open_ams.notifications` (topic `system`) naming the form and linking to its submissions. It never holds what was
    sent, so the message record (bodies kept two years) never outlives the submission.
  - **Needs attention:** every submission is an item (source `website_form_submissions`, permission
    `website.view_form_submissions`) until staff mark it done; the title names the form, never the sender.
  - **Who reads them:** a new permission `website.view_form_submissions`, held by the executive role, needed on top
    of Wagtail's page rights. The website editor builds forms but reads no submissions (D-0189: no member data).
  - **Spam**, no outside service: a hidden honeypot field; a signed time of when the form was shown, refused when
    missing, forged, older than a day or under `OPEN_AMS_WEBSITE_FORM_MIN_SECONDS` (3); both answered with the
    thank-you page so a robot learns nothing. A per-address rate limit, `OPEN_AMS_WEBSITE_FORM_RATE_LIMIT` posts an
    hour (10), counted in the database cache under a hash of the address with the secret key, answered 429 with the
    form. Caught posts are not stored; they are counted by reason in `open_ams_website_form_spam_total`.
  - **Retention:** each form keeps its submissions for its own number of days (new forms take
    `OPEN_AMS_RETENTION_FORM_SUBMISSIONS_DAYS`, 365); the nightly pruning job deletes older ones.
  - **Reporting:** submissions are not in the reporting catalogue. Marking a form's submissions for reports, and
    turning a submission into a person or an application, wait for a request.
- **Reason:** D-0185 and #131. Wagtail's form builder already stores, lists and exports submissions (principle "use
  what works", D-0183); the extra permission keeps personal data of the public away from page editors; keeping the
  content out of the email keeps it inside its retention. Claude's choices, open for the owner to overrule.
- **Status:** accepted by the owner, 2026-11-29.

## D-0191: The website switch and site name

- **Decision:** How #126 (PR #138) carries out D-0185's switch:
  - **Read per request.** `OPEN_AMS_WEBSITE` is checked on every request (a URL pattern subclass and checks in the
    views), not when the URLs are loaded.
  - **Hidden, not locked.** With the website off, the page screens are left out of the staff menus and dashboard,
    but their addresses (such as `/admin/pages/`) still answer for staff with page rights.
  - **No Sites screen.** `wagtail.sites` is not installed; the site name comes from `OPEN_AMS_SITE_NAME`, as in the
    portal. Wagtail's Site record stays underneath (D-0185: one site per install).
  - **One route label.** With the website on, 404 log lines and request metrics show the page pattern as the route,
    one bounded label rather than one per address (D-0099, D-0144).
- **Reason:** Made while building #126 and written in PR #138; recorded here so they are not only in a pull
  request. Reading the switch per request lets tests and installs turn it without reloading URLs; locking the screens
  too would add checks for no gain, since they hold no member data. Claude's choices.
- **Status:** accepted by the owner, 2026-11-29.

## D-0192: Media storage and caching of public pages

- **Decision:** How #132 carries out D-0185's operations items:
  - **Storage.** Uploaded files (images, documents, evidence, letters, report results) stay on the `media` volume by
    default. `OPEN_AMS_S3_BUCKET` moves them to an S3-compatible bucket through django-storages (with boto3, about
    30 MB in the image), with endpoint, region, prefix and addressing-style settings; the keys come from the standard
    `AWS_ACCESS_KEY_ID`/`AWS_SECRET_ACCESS_KEY` or the server's role. The bucket stays **private**: no public ACL, no
    signed links. A file's address is the install's own `MEDIA_URL` path either way
    (`open_ams.core.storage.PrivateS3Storage`), so pages, the page cache and the Content Security Policy
    (`img-src 'self'`, D-0143) are the same whichever storage holds the files.
  - **Renditions** (and only renditions: JPEG, PNG, GIF, WebP, AVIF) are answered at `/media/images/`: by Caddy from
    the volume, else by the app (`open_ams.website.media`), a day's `Cache-Control: public`. Originals and every other
    file never answer there. With a bucket every rendition passes through a web process; a CDN in front takes that
    load where it matters.
  - **Documents** linked from pages are served by Wagtail's view (its collection restrictions) at `/documents/`,
    behind the website switch. Its URLs were not mounted before, so a page linking a document failed to render.
  - **Page cache.** A page's answer is kept, in a database table of its own (`open_ams_page_cache`, so emptying or
    culling it never touches login limits; at most 5,000 entries; keys carry the release) only when it is the same
    for everyone who could get it: GET or HEAD without a query string, no session cookie sent, status 200, a page
    with no view restriction, and rendering it set no cookie (CSRF token on a form, session, messages). Only such
    requests are answered from it; `OPEN_AMS_WEBSITE_PAGE_CACHE_SECONDS` (600, `0` off). It is emptied, at once and
    again on commit, when a page is saved, published, unpublished, moved or deleted, a view restriction or
    members-only rule changes, a menu, a site setting (footer, theme, search engines), the Site, an image, a
    document or a redirect changes, and when what blocks show changes (groups, group terms, positions, people,
    publications and their runs). What changes with the date alone shows when the entry expires.
  - **Headers.** Kept pages carry `Cache-Control: public, max-age=OPEN_AMS_WEBSITE_MAX_AGE` (60) and `Vary: Cookie`;
    every other page answer `private`. A CDN is documented (what to cache, bypassing on the session cookie), not
    required; no purge call to a CDN.
  - **Backups.** The backup and its restore check (D-0146) already cover the volume. With a bucket the install
    guide asks for the bucket's own versioning or a nightly copy to a second bucket; the backup service does not copy
    the bucket.
  - **Not here:** a shared Redis or Valkey cache for several web pods (D-0095) and public bucket or CDN addresses for
    files wait for the Helm chart or a request.
- **Reason:** D-0185 and #132. Keeping file addresses on the install keeps the bucket private and the CSP unchanged
  at the cost of passing renditions through the app; a cache keyed on "no session cookie" rather than on the user
  needs no session lookup and cannot hand a member's page to anyone else; emptying the whole cache on any change is
  simpler than tracking which pages show what, and changes are rare next to page views. Claude's choices, open for the
  owner to overrule.
- **Status:** accepted by the owner, 2026-11-29.

## D-0193: The member directory

- **Decision:** How #133 builds the directory D-0185 scoped (off until staff turn it on, members-only by default):
  - **Module.** `open_ams.directory`, in the layers contract between `website` and `reports`. It holds the setting,
    the opt-outs, the portal page, the snippet, the staff panel and the search hook; the website page type lives in
    `open_ams.website` and the API endpoint in `open_ams.api`.
  - **Who is listed.** A person with a current membership (the statuses that hold) with this association whose type
    gives the existing benefit "Listed in the member directory", who has not opted out. Organizations are not listed
    in their own right; a person's current organization is a field. Staff choose who is listed by choosing the types
    that give the benefit, so there is no separate "listed types" list in the setting.
  - **Reading through the permission service.** A new actor `directory` (`directory_reader()`), like `visitor`
    (D-0186): the field policy says which fields it may ever see (names, preferred email, phone and extension, town,
    region, postal code, country, current role and organization, membership type; never street lines, dates of birth
    or sensitive fields) and its rows come only from its scopes, which return nothing while the directory is off.
    Many-row fields show the preferred row (email, phone, address) or the current ones (organization, role, type),
    joined with commas.
  - **The setting.** **Settings → Member directory** (executive role): on or off, the fields shown (from those the
    actor may see), the public fields among them, and the sites allowed to embed the snippet (`https://host` origins,
    one a line). A public field that is not shown, or an embedding line that is not an origin, is refused on save.
  - **Members.** A person with a current membership with this association sees the directory in the portal (a portal
    page, 25 a page): search by up to five words over names (and the organization when shown), a filter by
    membership type when it is shown, and the layer searches. The profile page shows whether they are listed with a
    button to leave or rejoin.
  - **The public.** Only with at least one public field: the website's "member directory" page type (one per site)
    and a snippet at `/directory/embed/` for other sites' iframes, both showing public fields only. The snippet
    answers 404 otherwise, is exempt from `X-Frame-Options` and sets `frame-ancestors 'self'` plus the setting's
    origins. Directory answers are never cached (`private, no-store`; the website page is kept out of the page cache
    of D-0192), since who is listed changes with memberships and opt-outs.
  - **API.** `GET /api/v1/directory/` for clients whose access names the new resource `directory`: what members see
    in the portal, paged by `limit`/`offset`. It reads as the directory actor, so the client's own record scopes do
    not apply; off, it answers 404.
  - **Opt-out.** A row `directory.OptOut` (with change history) per person, marked when staff made it. The member
    opts out or back in on the profile; staff do it on the member page (executive and membership roles). A staff
    opt-out cannot be undone by the member. The reporting catalogue gains `people.directory_opt_out`.
  - **Layers.** `open_ams.directory.registry.register_directory_search(DirectorySearch(key, label, apply, choices,
    public))` adds a filter (the REALTOR® layer's "Find a REALTOR®"); the portal's profile page gains
    `open_ams.portal.registry.register_profile_section` for sections like the directory's.
- **Reason:** D-0018, D-0185 and #133. Reading through an actor of its own keeps the directory inside the field
  policy and record scopes (D-0106) without exposing the member's or the API client's view; choosing listed people by
  a benefit of the membership type reuses what staff already set; not caching avoids showing someone after they opt
  out. Claude's choices, open for the owner to overrule.
- **Status:** accepted by the owner, 2026-11-29.

## D-0194: Website accessibility guards

- **Decision:** How #134 carries out D-0185's editor guards and D-0077's checks for the website:
  - **Alt text.** An image block (and a news post's image) needs its alt text, unless the editor ticks
    "decorative"; a decorative image is written with an empty `alt` and its alt text is dropped, so screen readers
    pass over it. The block keeps its own fields rather than Wagtail's `ImageBlock`, so stored pages keep their shape.
  - **Heading order** (`open_ams.website.headings`). Each page template gives the title as the one `h1`; below it,
    the headings editors add (rich text `h2` to `h4`, and the headings of call-to-action, people and report blocks,
    which their templates write as `h2`) must not skip a level or be empty. The check reads the page's block fields
    (`body`, a form page's `intro`), not the rendered page, so it runs on unsaved edits without a request or
    outside calls (videos, reports). Saving a draft goes through with the problems as a warning; the editor's
    Publish (now or scheduled) is refused with them (`open_ams.website.page_forms`). A page published another way (a
    workflow approved from the dashboard) is not checked again: the editor is where headings are written. The
    templates' own headings are covered by axe in the browser tests.
  - **Wagtail's user bar** is on every website page (`{% wagtailuserbar %}` in `website/base.html`): editors who may
    edit the page get Wagtail's content checker (axe, its default rules) on the live page, as they already do in the
    editor's preview. It shows only to signed-in users, so the page cache (D-0192) never holds it.
  - **Automated checks.** axe (WCAG 2.0 to 2.2 A and AA) with no Content Security Policy violation on every page
    type, images (with alt text and decorative), the friendly no-access page, search, a form and its thank-you page,
    the directory pages and the editor's user bar; a keyboard test that the skip link comes first and moves focus.
  - **Manual check** before each release: a keyboard and screen reader pass over the website templates, listed in
    [`plan/09-experience-and-reporting.md`](plan/09-experience-and-reporting.md) (7.11). Not done by Claude.
  - **Accessibility statement** (`ACCESSIBILITY.md` at the root, which GitHub shows on the repository page): WCAG
    2.2 AA as a target, not a conformance claim; what is checked; supported browsers and assistive technology;
    known limitations; barriers reported as public issues with the `accessibility` label (no disability, screenshot
    or recording asked for), acknowledged within 7 days like security reports; contributor rules for people and
    coding agents; the maintainer owns it and reviews it at each release.
- **Reason:** D-0077, D-0185 and #134. Checking the blocks rather than rendering the page keeps the check fast and
  free of side effects; warning on drafts and blocking only publishing lets editors keep their work while fixing it
  (staff first, D-0183). Claude's choices, open for the owner to overrule.
- **Status:** accepted by the owner, 2026-11-30.

## D-0195: Load test with public pages

- **Decision:** #136 adds the website to the load test (D-0149) and changes how the test runs:
  - **Website visitors:** 4,000 visits an hour at the peak (`LOAD_SITE_VISITS_PER_HOUR`), as many as the portal
    visits, signed out, each from its own invented address. A visit is the home page and three random public pages,
    with the images on them. One page view in four carries a campaign query string, which the page cache (D-0192)
    never answers, so cached and built pages are both measured. One visit in five searches the site, one in five
    searches the website directory page, one in twenty sends the contact form after a pause longer than the
    form's minimum fill time.
  - **Members** are drawn from people with a current membership of this association; one portal visit in three
    also opens the members-only page and searches the portal directory.
  - **Steady arrivals:** each Locust user starts at a random point of the first minute and paces its visits from its
    own start. Locust's `constant_pacing` counts from when the user was made, which kept users in step: a burst each
    minute, then a lull.
  - **A quiet start:** after `demo_data` the test names the demo association in `.env` (as the install guide does)
    and waits until no background job is due before measuring.
  - **Result** (2026-11-30, [`load-test.md`](load-test.md)): 95% of all requests under 200 ms, every page under
    500 ms for 95% (the slowest, the portal directory search, 440 ms), no failures, at most 1.14 GB of the 4 GB and
    0.85 of the 2 CPUs on average. The minimum server of D-0151 stays: 2 CPUs, 4 GB, 40 GB.
- **Reason:** #136, D-0185. D-0104 set no target for the website; as many website visits as portal visits at the
  peak is a guess on the high side for an association's public site, and the per-page numbers show how far it can
  go. The v0.1 figures were taken in lockstep and with the worker busy at the start, which made them harsher than
  a real peak; they are kept as they were and the change is noted beside them. Claude's choices, open for the owner
  to overrule.
- **Status:** accepted by the owner, 2026-11-30.

## D-0196: The API is the interface; free in the open-source sense

- **Decision:** The owner's additions to the mission and principles (D-0183):
  - **Every important record editable through the API.** People, organizations, groups, memberships, applications,
    requirements and credentials, documents, lists, reports, and later money and events can be read, created and
    changed through `/api/v1/`, through the same services, rules, permissions and change history as the screens.
    This widens D-0184's "API coverage" (reads for every core record, writes only where a service already owns the
    change) to writes for every important record, still in v0.6 Integrations.
  - **The interface is optional.** The staff shell, portal and website are one interface over the API and the
    database. A custom add-on can wrap any core function in its own interface using only the API and database, and an
    association can use the parts it wants. A screen never holds logic the API cannot reach.
  - **Free** means free in the open-source sense: no license fee, and the freedom to run, study, change and share it
    under the AGPL-3.0 (D-0011). Hosting still costs money; the estimate for a minimal install serving a website and
    about 5,000 members is about $30 to $35 a month, with a target of under $50
    ([`plan/03-product.md`](plan/03-product.md), "What it costs to run").
  - The "reduce complexity" principle's public example is a non-technical one (a renewal works out of the box; staff
    change only what is different), and the reasons for Python, Django and Wagtail are written down
    ([`plan/04-architecture.md`](plan/04-architecture.md)).
- **Reason:** Owner request, 2026-11-30. AI instrumentation (an MCP server on the API) is issue #153.
- **Status:** accepted by the owner, 2026-11-30.

## D-0197: No automated dependency update pull requests

- **Decision:** Supersedes the Dependabot part of D-0126 (and of D-0100). `.github/dependabot.yml` is removed; Python
  packages and GitHub Actions are bumped by hand. `pip-audit` in CI still fails on a known vulnerability in the locked
  packages. Wagtail stays on its LTS (D-0015), which a manual bump has to respect.
- **Reason:** Owner request, 2026-12-05: the update pull requests clutter the repository.
- **Status:** accepted by the owner, 2026-12-05.

## D-0198: Staff essentials before money

- **Decision:** A new milestone, **v0.3.2 Staff essentials** (tracker #188, issues #181 to #187), comes after v0.3.1
  and before v0.4 Money and the REALTOR® layer's no-money work. It holds the everyday staff jobs every AMS has, which
  were never written as issues:
  - add and edit people and organizations, their contact points and relationships, and an organization page (#181);
  - add a membership and a term by hand, and import existing memberships and terms (#182);
  - portal invitations, and applications for newcomers (#183): online is the default (a newcomer with no record
    signs up on the application path only, giving name and email and confirming it by code; general signup stays
    closed), and staff can also start an application on someone's behalf, which invites them to finish it (owner,
    2026-12-06);
  - import screens (#184), duplicate review and merge screens (#185), group screens (#186);
  - notes, tasks and one staff search box, as planned in 7.1 of `plan/09-experience-and-reporting.md` (#187).

  API writes (`POST`, `PATCH`) for people, organizations, their contact points, memberships, terms and group
  memberships move forward from v0.6 into these issues; the rest of D-0196's "every important record editable through
  the API" stays in v0.6.

  The definition of done (D-0113) gains a line: a staff user can do it from a screen, and an API client through the
  API where the record is meant to be editable (D-0196); a service that only tests reach is not done. A milestone that
  adds staff work closes after a walkthrough on a fresh, empty install (no demo data).
- **Reason:** An assessment on 2026-12-06, after the how-to guide (#179) was written: staff could not add or edit a
  person, add a membership by hand, import existing memberships, give a portal login, run an import or merge
  duplicates from a screen, and the API only read, so no path wrote these records. v0.1 and v0.2 issues were written
  as data models and engines; the staff-shell prototype (#22) measured reading only; the definition of done had no
  check that a person can use a feature, tests called services directly, and demo data filled every screen. Compared
  with other AMS products these are day-one features; the foundations (permissions, lifecycle, requirements,
  reporting) are in place, so most of the work is screens and thin services. The version number v0.3.2 avoids
  renumbering the later milestones again (as D-0178 and D-0184 did). The owner accepted every proposal,
  including the numbering and the API writes moved forward, and set #183's rule, 2026-12-06.
- **Status:** accepted by the owner, 2026-12-06.

## D-0199: Adding and editing people and organizations (#181)

- **Decision:** How #181 (D-0198) is built; each point is a default open to the owner's overrule.
  - **One edit service.** `open_ams.people.edit` creates and updates people and organizations, adds, changes and
    removes contact points and adds and ends relationships. Staff screens, the portal and the API all call it; it
    checks the action permission, the record scope and the field policy (D-0106), runs the model checks and records
    history. The form helpers the portal used (`portal/profile.py`) moved to `open_ams.people.forms`, so the staff
    screens and the portal build the same forms.
  - **Members** change only their own record and their own contact points through the portal, without an action
    permission (as before, D-0142); they never add organization contact points.
  - **Duplicates** are checked when a person is added and when a person's email or phone is added; a likely match is
    flagged for the Duplicates queue and the staff screen says so, never refused (D-0030).
  - **One preferred per kind:** a contact point saved as preferred takes it over from the owner's other one of that
    kind; a new primary relationship takes over from the current primary one.
  - **An organization's parent** follows the field rule of its kind: whoever may edit the kind may edit the parent,
    and only to an organization in their scope.
  - **Contact points get a UUID** (migration `people.0004`) so API clients can name them; API answers include it.
  - **API writes** (D-0172): the people resource gains a **write** level (add and change people and organizations,
    add, change and delete their contact points). `POST /people/`, `PATCH /people/{uuid}/`, the same for
    `/organizations/`, and `POST`, `PATCH`, `DELETE` under `/{people|organizations}/{uuid}/{email_addresses|phones|
    addresses}/`. A field closed to the client answers 403 with the field names; an invalid value 422 with the
    reasons per field; a row outside the client's scope 404. History records the client's id (`api_client`), never a
    name. Organizations are read at `GET /organizations/` and `GET /organizations/{uuid}/` under the people resource.
    Custom fields and relationships are not written through the API yet.
  - **Screens:** Organizations is a top-level sidebar item (after People) with its list and page; the relationship
    form offers up to 100 organizations at a time with a name search.
- **Reason:** D-0196 and D-0198: a change goes through the service that owns it, and a staff user and an API client
  can both make it. Moving the forms avoids two copies of the field-policy form logic; UUIDs avoid exposing database
  ids in the API.
- **Status:** proposed by Claude, 2026-12-06; accepted by the owner, 2026-12-07.

## D-0200: Adding memberships and terms by hand, the membership importer (#182)

- **Decision:** How #182 (D-0198) is built; each point is a default open to the owner's overrule.
  - **One edit service.** `open_ams.memberships.edit` adds a membership, adds a term and corrects a term; the staff
    screens and the API call it. It checks the action permissions (`add_membership`, plus `add_membershipterm` when a
    first term is added; `change_membershipterm` to correct), the record scopes of the holder, the association and
    the membership, and the field policy (D-0106).
  - **Starting status:** applied, provisional or active. An applied membership gets no term and no eligibility check
    (its first term comes when it is admitted; staff-started applications are #183). Every later status change is a
    move (D-0036). A person or organization cannot get a second open or held membership of the same type with the
    same association.
  - **Eligibility as a warning:** adding a provisional or active membership, or a join or renewal term, runs the
    type's checks; a failure is shown as warnings and staff go ahead by writing a note. The note is kept on the term
    (new field `MembershipTerm.note`, migration `memberships.0006`); the API answers 422 with the reasons under
    `eligibility` until a note is sent. A reinstatement or a term "entered by staff" skips the checks. Layer
    validators always apply.
  - **Term dates** default to the type's term rule (the next term starts the day after the latest one ends). A term's
    dates are corrected only while no other record links to it (billing's invoices, later); the note can always be
    changed. Terms have no UUID, so the API adds them but does not change them.
  - **Organizations** get the memberships panel on their page, through a new organization-page panel registry in
    `open_ams.people.staff` (Overview only).
  - **Importer:** one row is one person's membership with at most one term. The person is found by UUID, member number
    or email (the lookup moved from the credentials importer to `open_ams.people.imports`). A membership matches on
    its UUID or on type, association and (when given) join date. A new one keeps the row's status and end date as
    given, without checks or moves; a matched one whose status differs is an error row ("use a status move"). A term
    is added (granted "imported") when the row has a term start the membership does not have yet. Organizations'
    memberships are not imported. Ready-made mapping "Simple membership file": Member number, Membership type,
    Status, Joined, Ended, Term start, Term end.
  - **API:** the memberships resource gains a **write** level (add and change memberships and terms) and its read
    level now includes terms. Status moves stay with staff screens and jobs.
- **Reason:** D-0113, D-0196 and D-0198: staff and API clients can both make the change, through the service that
  owns it. Checks as warnings fit hand entry of records that often predate the rules; history imports must keep
  what was, so they bypass checks and moves but never change a stored status.
- **Status:** proposed by Claude, 2026-12-06; accepted by the owner, 2026-12-07.

## D-0201: Portal invitations, online applications for newcomers, applications started by staff (#183)

- **Decision:** How #183 (D-0198) is built; each point is a default open to the owner's overrule.
  - **One invitation service.** `open_ams.accounts.invitations` makes, sends, accepts, disables and enables; the
    member page, the bulk action on saved lists, the staff-started application and the API all call it. It checks
    the permission `accounts.add_invitation` (disable and enable: `accounts.manage_login`) and the person's record
    scopes. The grants for both live in `people/access.py`, because the starter roles do not exist yet when
    `accounts` loads.
  - **Tokens:** random, shown only in the email; the database keeps a SHA-256 hash. Opening the link does not use
    it up (mail scanners open links); setting a password, or choosing to sign in by emailed code, does. An
    invitation lasts **14 days**; a resend **replaces** the old one. Accepting confirms the email address.
  - **Who may be invited:** a person with an email address and no login, whose address is not another login. A person
    with a login gets no invitation; a started application sends them a plain message with the link instead.
  - **Disable and enable** a portal login from the person's page. A login of a staff member or superuser cannot be
    disabled there; staff logins are managed with the staff roles.
  - **Online signup** only on the application path: `/join/<type code>/`, for a type that takes online applications.
    A visitor gives name and email, confirms a six-digit emailed code, and only then gets a person record, a
    preferred email, a login (address confirmed) and lands in the application form. The pending signup lives in the
    session, so an abused address leaves no records. Codes last 10 minutes, 5 tries, 5 codes per hour per client and
    per address; a hidden field catches robots. A possible duplicate is flagged for staff (D-0030), never merged.
    General signup stays closed (D-0031).
  - **Staff-started application:** from the member page, or after "Add person". Staff choose a type and fill in
    what they know (everything optional), then either invite the person to review and send it (a draft,
    `ApplicationDraft`, prefills the portal form and goes away when sent; a person without a login gets an
    invitation that lands in the application) or submit it for them (`Application.submitted_by` records the staff
    member). Staff may enter a type that takes no online applications (a paper form); the invitation route needs
    an online type. The same checks and checklist steps apply (D-0164).
  - **API:** `POST /people/{uuid}/invitation/` (people write) and `POST /applications/` (memberships write; with
    `submit` true it submits for the person, otherwise it starts and invites). An API client has no staff user, so
    nothing is recorded as `submitted_by` or `started_by`; the change history names the client.
- **Reason:** D-0113, D-0196 and D-0198: staff and API clients can both do it, through the service that owns it.
  Hashing, non-consuming links, no records before the code is right and limits keep the open signup from becoming
  an account-farming door.
- **Status:** proposed by Claude, 2026-12-06; accepted by the owner, 2026-12-07.

## D-0202: Import screens (#184)

- **Decision:** How #184 (D-0198) is built; each point is a default open to the owner's overrule.
  - **Screens, no new rules.** Under Members in the sidebar, **Imports** lists every run (the history). **Upload a
    file** takes the importer (people, credentials, evidence, memberships, and any a layer registers) and a CSV or
    `.xlsx` file of up to 25 MB. The run page starts the mapping from the column names, a ready-made mapping or a
    saved one, lets staff choose a field for each column and the match key, and may save the mapping by name. **Save
    and run the test** queues the test run; when it is done the page shows the counts and **Run the import**. Both
    jobs run in the background as the staff member (D-0136); the page refreshes itself every 5 seconds while one
    runs, and shows rows done while importing. Every step calls `open_ams.imports.service`, so the permission
    checks are the framework's.
  - **Row by row.** A page lists each row's number, outcome, messages and duplicates, filtered by outcome. It shows
    **no cell values**: a read-only role may view runs, and what staff see of a person goes through the field
    policy. The report download holds the file's cells, is recorded as an access (D-0136), and needs the same view
    permission as before.
  - **History and files.** The original file is not kept: the rows copy it, and the report CSV reproduces it with
    each row's outcome. Rows go after `OPEN_AMS_RETENTION_IMPORT_ROWS_DAYS` (D-0136); the run, its counts and the
    changes in the change history stay, and after pruning the screens say so.
  - **Needs attention.** Failed imports and imports with refused rows link to the run page.
  - **Who.** No new permission: `imports.add_importrun` (upload, map, test, import) and `imports.view_importrun`
    (see runs, rows and the report) are already held by the executive and membership roles; accounting, education
    and read-only view only.
  - **No API yet.** The import screens are staff-only for now; an import over the API is not part of D-0198's
    list. Staff can still use `import_file` on the command line.
- **Reason:** D-0113, D-0196 and D-0198: staff can import from a screen. The screens only call the service that
  owns the steps. Showing outcomes without cells keeps the field policy (D-0106) intact on a screen any viewer opens.
- **Status:** proposed by Claude, 2026-12-07; accepted by the owner, 2026-12-07.

## D-0203: Duplicate review and merge screens (#185)

- **Decision:** How #185 (D-0198) is built; each point is a default open to the owner's overrule.
  - **One compare screen for every route.** `/admin/people/merge/A/B/` compares two people. The **Duplicates** list
    (under Members), the "Possible duplicates" items in Needs attention (D-0163) and **Merge with…** on the member
    page (a search by name or member number) all lead to it, so a pair the rules never flagged can be merged too.
    The list shows a pair only when the staff user may see both people (record scopes, D-0106).
  - **Choices.** Staff pick the record to keep (the one with a member number by default) and, for each field where
    both people have a different value, whose value stays; a value only one has is kept. This is `merge_people`'s
    `take`. Only fields the staff user may see are shown or chosen.
  - **What moves** is shown as counts per kind of record (contact points, memberships, credentials, groups, and so
    on, found by the same walk of relations the merge uses), only for kinds the staff user may view, not as lists of
    rows. A layer's records appear without code.
  - **Refusals** the service raises (two logins, overlapping terms) show on the page and nothing changes.
  - **Not a duplicate** marks the pair dismissed (`dismiss_pair`), so the rules do not flag it again. Merge needs
    `people.merge_person`; dismissing needs `people.change_duplicatepair`; read-only roles may open the list.
  - **No API.** Merge over the API is not part of D-0198's list.
- **Reason:** D-0030 and D-0198: staff can merge from a screen, through the service that owns the rules. Counts keep
  the screen small and inside the field policy.
- **Status:** proposed by Claude, 2026-12-07; accepted by the owner, 2026-12-07.

## D-0204: Group screens and API (#186)

- **Decision:** How #186 (D-0198) is built; each point is a default open to the owner's overrule.
  - **Screens.** **Groups** under Members in the staff sidebar (at `/admin/association-groups/`, because Wagtail's own
    user-group screens already hold `/admin/groups/`). The list filters by type and by active or ended; the group page
    shows the roster **as of a date** (`?on=`), the terms not in force that day, and the subgroups. Staff add or edit
    a group, find a person (by name or member number) and give them a position, correct a term, end a term, or end
    a person's membership in the group (every term in force). The member page's groups panel offers the same from
    the other side.
  - **Terms are ended, never deleted.** "Remove" means a last day, and a mistaken end is reopened by clearing the end
    date, so history stays (D-0028).
  - **Code lists** (group types and positions) are under Settings as **Group types** and **Group positions**; a
    retired position cannot be given.
  - **Permissions.** Existing ones: `groups.add_group` and `change_group` for groups, `add_groupmembership` and
    `change_groupmembership` for terms. Fields go through the field policy (D-0106); the parent group is edited
    with the type.
  - **API.** `/api/v1/groups/` (list, read, add, change) and `/api/v1/groups/{uuid}/members/` (the roster on a date or
    all terms; add; change a term, where setting `end_date` ends it and `null` reopens it). API clients are opted in
    field by field: name, type, description, dates, visibility and a term's position and dates; not the UUID, the
    type's code or the record's timestamps. Members and website visitors see what they did before.
  - **Terms are identified by their integer `id`.** A term has no UUID and adding one needs a change-history
    trigger migration; the `id` is only valid under its group in the URL.
  - **Editing a term needs the change permission too**, because the field policy asks for it on any edit, so an API
    client that adds terms holds `change_groupmembership` as well as `add_groupmembership`.
- **Reason:** D-0113 and D-0198: staff can manage a group's people from a screen and clients through the API, with
  history kept and the field policy and record scopes applying as everywhere else.
- **Status:** proposed by Claude, 2026-12-07; accepted by the owner, 2026-12-07.

## D-0205: Staff notes, tasks and the search box (#187)

- **Decision:** How #187 (D-0198) is built; each point is a default open to the owner's overrule.
  - **New module `open_ams.staffwork`** (same layer as groups and accounts): `Note` on a person or an organization and
    `Task` with a title, details, assignee, due date and an optional link to any record. Both keep change history.
  - **Notes** show on the member and organization page (pinned first, then newest) with author and date. The author
    may edit or delete a note for **24 hours**; with the change or delete permission, any time. Anyone who may add
    notes may pin or unpin any note. All staff roles see notes, including `read_only`; nobody outside staff does, and
    there is no API for notes or tasks (screens only; notes are staff-private).
  - **Roles.** `executive`: everything. `membership`: view and add notes; everything on tasks. `accounting` and
    `education`: view and add notes; view, add and change tasks. `read_only`: view both.
  - **Tasks.** A generic link through a registry of linkable record kinds (`staffwork.links`; people and organizations
    to start, layers add more). Merging two people repoints their tasks. An assignee is an active login holding a
    role, as in Needs attention. **Tasks** is a top-level sidebar item (`/admin/work/tasks/`): mine or all, open or
    done. The member page lists the record's open tasks.
  - **Dashboard and queue.** A **My tasks** tile on the dashboard (soonest due first, overdue marked). Overdue tasks
    are a Needs attention source whose title holds no task text, because a task title may name a person.
  - **Search.** The first admin search area, so the sidebar search box opens `/admin/work/find/?q=`. At least two
    characters. People: name words (trigram index), preferred name, member number, email (contains) and phone (digits,
    at least four). Organizations: name words. Rows go through the permission service; one match goes straight to its
    page. Layers add a provider with `staffwork.search.register_provider`.
- **Reason:** D-0198 and D-0010: staff keep context on a member, follow up on work and find a record from anywhere,
  without a workflow engine.
- **Status:** proposed by Claude, 2026-12-07; accepted by the owner, 2026-12-07.

## D-0206: First-run setup: the association and the first staff account (#198)

- **Decision:** A fresh install sets up its association and its first staff account without editing `.env`, or
  entirely from `.env`. Supersedes the "a setting names this install's association" part of D-0029.
  - **The association is stored in the database** (`people.ThisAssociation`, one row). `OPEN_AMS_ASSOCIATION` (a
    UUID) still overrides it when set. Only an organization of kind association can be stored; there is one, so a
    second is never made by setup.
  - **The environment wins and is locked (owner).** `OPEN_AMS_ASSOCIATION_NAME`, `_EMAIL`, `_PHONE`, `_WEBSITE` and
    `_ADDRESS_*` are written to the association at every `migrate` (made and stored when there is none and the name
    is set). A detail set there is shown read-only on the setup screen, and the people edit service refuses changes
    to it from staff and API clients (the name and website, and the association's preferred email, phone or address
    row of a kind the environment sets); sync writes are allowed. Details not in the environment are entered on the
    screen and edited later on the organization page.
  - **A one-time setup link (owner).** While setup is unfinished, `migrate` prints `/setup/?token=...` to standard
    output (not to the logs, since it holds a secret). Only the token's SHA-256 hash is stored; each `migrate` makes a
    new one (the old link stops working); `setup_link` prints a fresh one; `OPEN_AMS_SETUP_TOKEN` fixes it for scripted
    installs. Without a valid token the screen refuses (403). The token moves into the session and the address bar
    drops it.
  - **The first admin from the environment (owner).** `OPEN_AMS_ADMIN_EMAIL`, `_GIVEN_NAME` and `_FAMILY_NAME` make
    that login at `migrate`, with no password (it signs in by emailed code).
  - **The first staff account** (from the screen or the environment) is a superuser, as `createsuperuser` makes, with
    the starter Executive role, a verified login address, a person record with that email address and an employee
    relationship to the association. A password is optional on the screen. A login that already exists with that
    address (from `createsuperuser`) is completed instead of refused.
  - **Setup is finished** once there is an association and an active staff login with a role; then the link stops
    working and `/setup/` answers 404. An upgraded install that already has both is finished at its next `migrate`.
    The demo data stores its association and finishes setup.
  - **Organizations get a website** (pages, API, catalogue) (owner). At finish, the association's address, phone and
    email fill the website footer if all three of its fields are blank.
  - Staff pages that need the association and find none say to finish the first-run setup.
- **Reason:** The empty-install walkthrough of #188 found a fresh install unusable without editing `.env` and running
  shell commands: no association and a first login without a role. D-0198 asks that staff can do the work from a
  screen.
- **Status:** the four points marked (owner) accepted by the owner, 2026-12-06; the rest proposed by Claude,
  2026-12-06, and accepted by the owner, 2026-12-07.

## D-0207: The import mapping starts filled in (#199)

- **Decision:** Refines D-0202's start step; a default open to the owner's overrule.
  - **Applied at upload.** A new import is mapped by its column names (field keys, labels and aliases,
    `service.suggest_mapping`) as soon as the file is uploaded, so the run page opens with the matching columns
    chosen and a message saying how many matched. **Use** stays for switching to a ready-made or saved mapping, or
    back to the name match.
  - **The match key.** Rows are matched on the first of the importer's match keys that a mapped column fills, in the
    importer's order (people: UUID, member number, email, then text custom fields); none when no column fills one.
    The name match from **Use** sets it the same way.
  - **A suggestion staff may not use** (a field outside their rights) is not applied: the run stays unmapped and
    staff choose the fields, as before.
  - The `import_file` command is unchanged: it maps by names only with `--suggest` and matches only with `--match-on`.
- **Reason:** The empty-install walkthrough (#188, item 3) found every column on "(do not import)" although "Match
  columns by their names" was the selected start, with nothing saying **Use** had to be pressed.
- **Status:** proposed by Claude, 2026-12-07; accepted by the owner, 2026-12-07.

## D-0208: Renew, ended terms and empty application types on the membership screens (#200)

- **Decision:** Refines D-0200 and D-0201; each point is a default open to the owner's overrule.
  - **Renew** is offered on a provisional, active or suspended membership that has a term; a lapsed or ended one is
    reinstated with a status move and **Add term**, which stays as it was. It opens the term form with "Renewed" and
    both dates of the next term filled in. It records the term only (dues come with billing).
  - **An ended term is confirmed, not refused or corrected.** Adding a provisional or active membership, adding a term
    or changing a term's end date so that the latest term and its grace period are over shows what the daily job will
    do and asks staff to tick "Save anyway". The status is not changed for them: a membership cannot start as lapsed
    (D-0036). No warning while a status move is scheduled, which the job leaves alone. The API and the importer keep
    what they are given, as before (D-0200).
  - **Start an application** says why no type is offered: no active type, none a person can hold, or the person holds
    or has applied for them all. Online applications do not limit the list (staff may enter a paper form, D-0201), but
    a type that takes none offers only submitting on the person's behalf, and the screens say so. Staff who may change
    membership types get a link to them.
- **Reason:** The empty-install walkthrough of #188 (items 4, 5 and 8).
- **Status:** proposed by Claude, 2026-12-07; accepted by the owner, 2026-12-07.

## D-0209: Merge drops repeated contact points (#201)

- **Decision:** Refines D-0135 and D-0203; each point is a default open to the owner's overrule.
  - **The same one** means: an email address in any case; a phone with the same digits and the same extension digits
    (so a number written with and without its country code counts as two); a postal address with the same lines, town,
    region, postal code and country, ignoring case and spacing (so "St" and "Street" count as two).
  - **Whatever the type.** The survivor's row stays with its own type and preferred flag. A repeat within the merged
    person's own rows is dropped too. Rows the survivor already listed twice are left alone.
  - **Opt-outs carry over.** "No calls", "no texts" and "no mail" on a dropped row are set on the row that stays, so a
    merge never opts someone back in.
  - **Pointing rows move.** Sent messages, and any later record that points to a contact point, point to the row that
    stays.
  - **The merge record** lists each dropped row by kind and UUID, with the UUID that stayed. It holds no values; the
    change history of the dropped rows has them.
  - People only, as merging is (D-0135).
- **Reason:** The empty-install walkthrough of #188 (item 6) found the same phone number listed twice after a merge.
- **Status:** proposed by Claude, 2026-12-07; accepted by the owner, 2026-12-07.

## D-0210: Organization people, task subjects and group search (#202)

- **Decision:** Refines D-0199, D-0204 and D-0205; each point is a default open to the owner's overrule.
  - **Add a person from an organization.** The People section of an organization's page offers **Add a person**: find
    the person by name or member number, then give role, start date and primary. It saves through the same edit
    service as the person's page and needs the same permission to add a relationship. Group screens use the same
    person search, which matches each word of a name (so a full name finds the person) and searches member numbers
    only for staff who may see them.
  - **Tasks name their record.** The task list and the task page show the person's or organization's name, linked, to
    staff who may see the record; without the right to see the name, the kind of record. A linkable kind gives its
    name through `staffwork.links.register(..., name)`. Overdue-queue titles still hold no names.
  - **Groups in the search box.** By words of the name, ended groups included, through the permission service, with
    the group type beside each.
  - **Layers.** `staffwork` was on the same layer as `groups` and `accounts` (D-0205); it now sits above them, so it
    may read groups. Neither imports it.
- **Reason:** The empty-install walkthrough of #188 (items 7, 9 and 10).
- **Status:** proposed by Claude, 2026-12-07; accepted by the owner, 2026-12-07.

## D-0211: Directory opt-out while the directory is off (#203)

- **Decision:** Refines D-0193. While the member directory is off, the member page still offers **Take out of the
  directory** and **Remove the opt-out**, with a line saying that a change takes effect when the directory is turned
  on; the confirmation after taking someone out says the same.
- **Reason:** A member may ask to be left out before the directory is turned on; hiding the action would leave staff
  nowhere to record it. Found in the empty-install walkthrough of #188 (item 12).
- **Status:** proposed by Claude, 2026-12-07; accepted by the owner, 2026-12-07.
