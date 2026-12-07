# Roadmap and first release

Session 10, 2026-11-27. Turns the decisions of sessions 0 to 9 into an ordered build plan with GitHub issues.
Questions 10.1 to 10.6 are from [`00-plan-for-the-plan.md`](00-plan-for-the-plan.md) section "Session 10"; 10.7 to
10.14 are the items earlier sessions left for this one. The owner accepted every proposed answer. Decisions D-0111 to
D-0123 in [`../decisions.md`](../decisions.md).

Read for this session: every session output, [`03-product.md`](03-product.md) (the one-year goal: one association
runs a full renewal cycle) and the research's 60-week roadmap ([`01-research-summary.md`](01-research-summary.md)).

## Why not the research's roadmap

The research puts M1 sync, COE, dues and Stripe in its first 16 weeks. That order does not fit our decisions: M1
access does not exist (D-0005), money is provisional until the accountant's review (D-0044 to D-0055), and the core
must stand on its own before a layer (D-0002, D-0025). So the core comes first, money starts when the accountant's
answers are in, and the REALTOR® layer's work that needs no money can move ahead if they are late.

No calendar dates. The order is fixed; the only date target is the one-year goal (D-0008).

## Milestones (10.1, 10.2)

| Milestone | Contents | Starts |
|---|---|---|
| **v0.1 Skeleton** | Repository scaffold and CI; the platform pieces everything else stands on: the permission service (D-0106), the reporting catalogue base (D-0070; the field policy sits on catalogue fields), `open_ams.jobs`, a minimal `open_ams.notifications` with the direct backend (login codes need email), change history; people, organizations, relationships, contact points, custom fields, groups, merge, import; the staff-shell prototype; logins with staff MFA and a portal profile page; the security baseline; the demo data generator; Compose deployment, backups, health, metrics and logs; a signed image; the load test and footprint measurement | now |
| **v0.2 Memberships and reporting** | Membership types, the lifecycle service, terms, applications (without payment), the requirement engine, evidence, credentials, letters; saved lists, the report builder (list and summary reports), JSON output, published reports, the work queue, dashboard tiles, standard membership reports; the first API endpoints and API client tokens | after v0.1 |
| **v0.3 Website and directory** | The optional `open_ams.website` module (D-0076): public pages edited in the Wagtail admin, menus, redirects, sitemap and SEO fields, forms by Wagtail's form builder, members-only pages, the member directory (portal page, embeddable snippet, API endpoint, opt-out), theme settings for the portal and the website (D-0077), page search, a demo site; scope settled in #105 (D-0185, 10.15) | done 2026-11-30 (D-0178); tracker #106, release 0.2.0 |
| **v0.3.1 Staff admin polish** | The staff admin fixes from the #121 visual pass: the `/admin/pages/` 500, branding (colours and logo), shared spacing, summary lines, tables and forms, a grouped sidebar, report and saved-list pages, dashboard tiles, the needs-attention and person pages; plus the staff login landing in the portal (#120). On Wagtail 7.4 LTS (D-0015) | after v0.3, while the accountant's review is out; tracker #162 |
| **v0.3.2 Staff essentials** (D-0198) | The everyday staff jobs: add and edit people, organizations and their contact points, an organization page; add memberships and terms by hand and a membership importer; portal invitations and applications for newcomers; import, merge and group screens; notes, tasks and one staff search box; API writes for these records (moved forward from v0.6) | after v0.3.1, before v0.4 and the REALTOR® layer; tracker #188 |
| **v0.4 Money** | Ledger service, products and prices, bill runs, Stripe, cheques and deposit batches, refunds, credits and write-offs, sales tax, the posting file export, payment at application, money reports; the load test again with payments | after v0.3, when the accountant's review is in |
| **v0.5 Events and communications** | Events and courses, registration with ticket products, waitlists, credits and transcripts, check-in, attendance import; message templates, subscription topics and one-click unsubscribe, delivery webhooks and bounces, provider and hand-off backends, list sync, iCal; event pages on the website | after v0.4 |
| **v0.6 Integrations** (D-0184) | The integration framework `open_ams.integrations` (connections, field mappings as data, exchange log, test connection, retries, failures in "Needs attention"); outgoing event webhooks; every core record in the API, and every important record editable through it (D-0196); a full data export; optional pre-built integrations that staff can change: QuickBooks Online (moved from v1.0), Mailchimp and Constant Contact list sync (moved from v0.5), then the owner's pick of Zoom/Teams attendance, Xero, Twilio SMS, address checks, LMS completions | after v0.5 |
| **v0.7 REALTOR® layer** | In the order of 10.10; its M1 adapters use the v0.6 integration framework | after v0.6, or earlier (below) |
| **v1.0** | Renewal-cycle ready: hardening, the SAQ A check against current PCI SSC guidance, install and upgrade docs, on Django 6.2 LTS (the QuickBooks Online connection moved to v0.6, D-0184) | after v0.7 |

**Website first (D-0178):** the owner moved the website and directory in after v0.2 on 2026-11-28; the milestones
after it moved up one number (money is v0.4, events v0.5, the REALTOR® layer v0.6). Decisions written before D-0178
use the old numbers.

**Integrations (D-0184, accepted 2026-11-29):** the owner's milestone of optional, customizable integrations with
common providers, following the principles of D-0183. It is v0.6, after events and communications; the REALTOR® layer
moved to v0.7. v0.5 keeps the hand-off backend and the list-sync interface; the Mailchimp and Constant Contact
adapters and the QuickBooks Online connection are v0.6. Decisions written before D-0184 call the REALTOR® layer
v0.6.

**Staff essentials first (D-0198):** v0.3.2 comes after v0.3.1 and before everything below.

**If the accountant is late:** v0.3.1 and v0.3.2 go first. When they are done and the review is still not in, the REALTOR® layer's work that needs no
money (mock and file adapter, mapping and import, COE and Fair Housing, offices and DR) goes next; its dues products
wait for v0.4.

The skeleton is bigger than "people and logins" because three of its pieces are foundations other modules must
not build around later: the permission service, the catalogue base that carries the field policy, and the
notifications module.

## Issues (10.3)

- One **GitHub milestone** per release above, and one **tracker issue** per milestone that lists its contents:
  #32 (v0.1), #33 (v0.2), #106 (v0.3), #162 (v0.3.1), #188 (v0.3.2), #34 (v0.4), #35 (v0.5), #124 (v0.6), #36 (v0.7), #37 (v1.0).
- **v0.1 had its child issues from the start** (list below; done, #32 closed 2026-11-27). Later milestones keep a
  checklist in their tracker; their child issues are written when the milestone starts (v0.2: below; done, #33
  closed 2026-11-28), from the session documents, so they match what we learned on the
  way.
- Every child issue names the decisions it carries out and links the session document.

### v0.1 child issues

| # | GitHub | Issue | Decisions |
|---|---|---|---|
| 1 | #11 | Project scaffold: uv, Django, `open_ams` and `open_ams_realtor` packages, settings, local PostgreSQL 18, `check.sh` with ruff, pytest, import-linter, migration checks and `reuse lint` | D-0015, D-0016, D-0022, D-0024, D-0116 |
| 2 | #12 | CI: GitHub Actions running `check.sh` on a PostgreSQL service; DCO check; pip-audit, secret scan; Dependabot or Renovate | D-0103, D-0100, D-0117 |
| 3 | #13 | `open_ams.jobs` on Procrastinate, the worker process, schedules, job pruning | D-0019, D-0108 |
| 4 | #14 | Change history: django-pghistory, Wagtail's audit log, login and admin action records | D-0021, D-0100 |
| 5 | #15 | Reporting catalogue base: sources, fields, relations, field keys, the sensitive flag | D-0070, D-0101 |
| 6 | #16 | Permission service: action permissions, starter roles as data, field policy, record scopes | D-0106 |
| 7 | #17 | People: Person, Organization, Relationship, contact points, code lists, custom fields | D-0026, D-0027, D-0033 |
| 8 | #18 | Groups with types, positions and terms; associations as Organizations | D-0028, D-0029 |
| 9 | #19 | Duplicates and merge with UUID redirects | D-0030 |
| 10 | #20 | Import framework: mapping, test run, report | D-0032 |
| 11 | #21 | Demo data generator (management command, any size) | D-0103 |
| 12 | #22 | Staff-shell prototype: dense member page, 10,000-member list, mocked bill-run screen; decide Wagtail admin or our own staff UI | D-0017, D-0120 |
| 13 | #23 | Minimal `open_ams.notifications`: message records and the direct backend | D-0062 |
| 14 | #24 | Logins: django-allauth, password rules and breach check, email code, passkeys, staff MFA, lockout, rate limits, session lengths | D-0031, D-0078, D-0100 |
| 15 | #25 | Portal shell at `/portal/`: login and profile page through the field policy | D-0075, D-0106 |
| 16 | #26 | Security headers and CSP; `SECURITY.md` | D-0100 |
| 17 | #27 | JSON logs, `/metrics`, `/healthz`, `/readyz`, optional Sentry-compatible errors | D-0099 |
| 18 | #28 | Container image and Compose deployment with an install guide | D-0023, D-0094 |
| 19 | #29 | Backups and restore script for one server | D-0097 |
| 20 | #30 | Release build: image scan, cosign signature, SBOM, GHCR | D-0103 |
| 21 | #31 | Load test (Locust: portal logins and staff pages) and footprint measurement; set the minimum server | D-0104, D-0110 |

The staff-shell prototype (#22) comes right after People (#17), before other screens are built (10.11).

### v0.2 child issues

Written when v0.2 started (2026-11-27), from sessions 4, 7 and 9; tracker #33. The tracker's checklist became these
issues: the requirement line split into credentials, evidence, the engine, and reminders with sanction batches.

| # | GitHub | Issue | Decisions |
|---|---|---|---|
| 1 | #68 | Membership types, memberships and terms | D-0025, D-0029, D-0034, D-0035, D-0037 |
| 2 | #69 | Lifecycle service and staff-confirmed batches | D-0021, D-0025, D-0036, D-0041 |
| 3 | #70 | Needs attention queue | D-0069, D-0106 |
| 4 | #71 | Applications without payment | D-0026, D-0036, D-0038, D-0069 |
| 5 | #72 | Credentials | D-0025, D-0042 |
| 6 | #73 | Evidence and member submissions | D-0040, D-0069 |
| 7 | #74 | Requirement engine | D-0025, D-0039, D-0069 |
| 8 | #75 | Reminders and sanction batches | D-0036, D-0041, D-0042, D-0062 |
| 9 | #76 | Letters and certificates | D-0023, D-0043, D-0099 |
| 10 | #77 | Saved lists and bulk actions | D-0036, D-0065, D-0070, D-0071, D-0106 |
| 11 | #78 | Report builder: list and summary reports | D-0021, D-0043, D-0070, D-0072, D-0121 |
| 12 | #79 | First API endpoints and API client tokens | D-0018, D-0106, D-0107, D-0108 |
| 13 | #80 | JSON output and published reports | D-0062, D-0069, D-0080, D-0081, D-0107, D-0108 |
| 14 | #81 | Standard reports and the dashboard | D-0069, D-0072, D-0074 |
| 15 | #82 | Optional reporting schema views | D-0070, D-0073, D-0098, D-0106 |
| 16 | #99 | Operating (fiscal) year (added after #81, D-0175's caveat) | D-0016, D-0072, D-0174, D-0177 |

Memberships come first (#68, #69); the work queue (#70) comes before the modules that feed it; credentials (#72) and
evidence (#73) come before the requirement engine (#74); API client tokens (#79) come before published reports (#80).
Not in v0.2: payment (v0.4 since D-0178), sends and list sync (v0.5), cross-tabs, charts and scheduled reports (after v1.0,
D-0121).

## Definition of done (10.4)

A feature is done when:

- `tools/check.sh` passes, locally and in CI;
- a staff user can do it from a screen, and an API client through the API where the record is meant to be editable
  (D-0196); a service that only tests reach is not done (D-0198);
- it has tests, and a Playwright test if it is part of a key journey (join, renew and pay, event registration,
  staff bill run);
- the docs it changes are updated (`docs/README.md` lists them);
- the demo data generator covers its records;
- its migrations follow D-0098 (no downtime, no manual SQL, no rename or drop in the same release);
- its catalogue fields, permissions, field policy entries and scopes are registered;
- every user-facing string is marked for translation;
- portal and website pages pass the axe check (D-0077);
- its log lines, metrics and error reports carry no personal data (D-0099);
- the release notes have a line for it.

## Pilot (10.5)

Look for a pilot association once money (v0.4) starts, when memberships and money are on the way to working end to end, so
the pilot can run its renewal cycle on v1.0.

## Going public (10.6)

Superseded by D-0180 (2026-11-28, #114): the repository goes public now, before the v0.1.0 tag, with no trademark
search first and without waiting on NAR legal (mark questions wait for the REALTOR® layer, D-0182). When it goes public,
the owner turns on private vulnerability reporting in the repository settings, which `SECURITY.md` points reporters
to (D-0143).

Release images at going public (D-0147): there is no history rewrite (D-0181); make the two GHCR packages
(`open-ams`, `open-ams-backup`) public in their package settings and delete the `test-*` trial tags; the first `v*`
tag then publishes, signs keyless and verifies on its own (the workflow reads the repository's visibility).

**Done 2026-11-28 (#114):** the repository and both GHCR packages are public, private vulnerability reporting and
secret scanning are on, a full-history gitleaks scan was clean, the trial tags are gone, and v0.1.0 is the first
release.

## License headers (10.7)

Every source file carries an SPDX header `SPDX-License-Identifier: AGPL-3.0-or-later`; `reuse lint` in `check.sh`
enforces it. Layers in this repository are AGPL as well.

## DCO check (10.8)

A small GitHub Actions job fails a pull request if any of its commits lacks a `Signed-off-by` line. No third-party
app.

## The M1 mock (10.9)

The upgraded mock M1 server lives in its own **private** repository, `m1-mock`, built from `frankenmock`'s
`mock1_server` (D-0082), under the **MIT** license so other vendors can use it. NAR's M1 Developers Guide stays out of
it (it stays in `mock_one`). It goes public only once it holds nothing from NAR.

## Order of the REALTOR® layer (10.10)

1. The mock (`m1-mock`) and the file adapter.
2. Mapping and import of M1 records onto core records (D-0083), with the access codes as field policy (D-0084).
3. COE and Fair Housing rules (D-0086), after checking the NAR Policy Manual dates.
4. Offices, the Designated REALTOR® role and DR certification (D-0088).
5. Dues products: NAR, state and local dues and unreported-licensee lines (needs v0.4).
6. RPAC and Find a REALTOR® (D-0091, D-0092); the search is added to the v0.3 member directory.
7. eCommerce (D-0089) and the real M1 API adapter: when access exists.

## Staff-shell prototype (10.11)

Early in v0.1, right after the people models (#22): a dense member page, a list of 10,000 demo members, and a
mocked bill-run screen. It decides between Wagtail admin and our own staff UI (2.3 in
[`04-architecture.md`](04-architecture.md)) before more screens are built. The result is recorded as a decision. Done: Wagtail admin (D-0138).

## Reporting in the first releases (10.12)

The catalogue, saved lists and the builder with list and summary reports, JSON output and published reports in
v0.2. Cross-tabs, charts and scheduling come after v1.0 at the earliest.

## Later (10.13)

Built when a pilot or a layer asks for them, not in the releases above:

- Events: guests, self check-in, recurring events, tracks, live Zoom/Teams connections, instructor pay.
- SMS as a notification backend (D-0067).
- Ethics complaints and arbitration (D-0093).
- The OIDC provider for SSO out (D-0079), SAML.
- OAuth client credentials for API partners (D-0107).
- The hosted-option operations kit (D-0096).
- Report cross-tabs, charts and scheduling.
- State licence file adapters (D-0087), MLS and lockbox vendor adapters (D-0090).
- Household and family memberships.

## Versioning (10.14)

0.x releases until v1.0; v1.0 ships on Django 6.2 LTS (D-0015).

## Website and directory (10.15)

Added 2026-11-28 (D-0178). The plan decided the website in session 7 (D-0076, D-0077,
[`09-experience-and-reporting.md`](09-experience-and-reporting.md)), but no milestone carried it. #105 settled its
first-release scope on 2026-11-29 (D-0185): one site per install; the module always installed and switched on by
`OPEN_AMS_WEBSITE`, `/` redirecting to `/portal/` when it is off; standard page types with a published-report block;
forms stored, emailed and queued, with a honeypot and rate limit instead of a captcha; the directory off until staff
turn it on, then members-only; no page importer (redirects take a CSV); public-page caching and S3 storage by
setting. Event pages come with the events module (v0.5) and Find a REALTOR® with the layer (v0.7); both build on
this milestone.

### v0.3 child issues

Written when v0.3 started (2026-11-29), from #105 and D-0185; tracker #106 (done, closed 2026-11-30; released
as 0.2.0).

| # | GitHub | Issue | Decisions |
|---|---|---|---|
| 1 | #126 | Website module: switch, site setup and page serving | D-0017, D-0076, D-0138, D-0185 |
| 2 | #127 | Page types, StreamField blocks, menus and footer | D-0076, D-0081, D-0106, D-0185 |
| 3 | #128 | Theme settings for the portal and the website | D-0077, D-0143, D-0185 |
| 4 | #129 | Redirects, sitemap, robots.txt, SEO fields and page search | D-0020, D-0076, D-0185 |
| 5 | #130 | Members-only pages and website editor permissions | D-0076, D-0106, D-0185 |
| 6 | #131 | Website forms: submissions, notification and spam protection | D-0062, D-0076, D-0108, D-0139, D-0163, D-0185 |
| 7 | #132 | Media storage and caching of public pages | D-0094, D-0095, D-0143, D-0146, D-0185 |
| 8 | #133 | Member directory: portal page, snippet, API endpoint, opt-out | D-0076, D-0092, D-0106, D-0142, D-0172, D-0185 |
| 9 | #134 | Website accessibility: axe checks and editor guards | D-0022, D-0077, D-0113, D-0185 |
| 10 | #135 | Demo site | D-0137, D-0185 |
| 11 | #136 | Load test with public pages | D-0149, D-0151, D-0185 |

The module and page serving come first (#126), then page types (#127) and the theme (#128) the other pages use;
caching (#132) comes after members-only pages (#130) so that private pages are never cached; the demo site (#135)
and the load test (#136) come last. Each page template gets its axe check in its own issue; #134 adds the editor
guards and checks every template.

### v0.3.2 child issues

Staff essentials (D-0198), tracker #188. Found after v0.3: the staff jobs every AMS has were never issues.

| Order | Issue | Title | Decisions |
|---|---|---|---|
| 1 | #181 | Add and edit people and organizations: services, screens, organization page, API writes | D-0026, D-0027, D-0030, D-0106, D-0172, D-0196 |
| 2 | #182 | Add memberships and terms by hand, membership importer, API writes | D-0032, D-0036, D-0037, D-0153 to D-0158 |
| 3 | #183 | Portal invitations, and applications for newcomers | D-0031, D-0139, D-0141, D-0164 |
| 4 | #184 | Import screens | D-0032, D-0136, D-0163 |
| 5 | #185 | Duplicate review and merge screens | D-0030, D-0163 |
| 6 | #186 | Group screens | D-0028, D-0152, D-0204 |
| 7 | #187 | Notes, tasks and one staff search box | D-0010, D-0020, D-0175, D-0205 |

#181 first, then #182; #184 after #182 (the membership importer). The milestone closes after a walkthrough on a
fresh, empty install: add a person and an organization, import members, add and renew a membership by hand, invite
to the portal, merge a duplicate, staff a committee, write a note and a task, find someone with the search box.

## Open questions

None left open by the owner in this session. Carried:

| Question | When | Proposed default |
|---|---|---|
| The accountant's review of [`07-money.md`](07-money.md), sent as [`07-money-accountant-review.md`](07-money-accountant-review.md) | before v0.4 | answers supersede the provisional decisions |
| Wagtail admin or our own staff UI | v0.1, #22 | answered: Wagtail admin (D-0138) |
| DRF or Django Ninja | v0.2, first endpoint | the simpler of the two on one endpoint |
| Measured footprint and minimum server size | v0.1, #31 | answered: 2 CPUs, 4 GB stays ([`../load-test.md`](../load-test.md), D-0151) |
| Trademark search and NAR legal's answer | before going public | answered: neither gates going public (D-0180) |
| Integrations milestone: accept it, its place and its pre-built list (D-0184) | before v0.5 ends | answered: accepted as v0.6 (2026-11-29); the candidates after QuickBooks Online, Mailchimp and Constant Contact are picked when v0.6 starts |
| NAR Policy Manual dates for COE, Fair Housing and DR dues | before the layer's step 3 | checked then |
