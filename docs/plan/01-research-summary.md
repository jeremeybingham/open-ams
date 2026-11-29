# Research summary: `crm_research.pdf`

Summary of *Realtor Association Member Management Software: Competitive Analysis, Gap Analysis & Development
Roadmap* (28 pages, printed to PDF 2026-10-27, scanned with no text layer). Read in session 0 (2026-11-27). This page
records what the research says and how far to trust it. Our own analysis is in
[`02-what-a-competitive-ams-needs.md`](02-what-a-competitive-ams-needs.md).

## What it covers

1. A feature matrix for five realtor-association AMS products: **RAMCO** (Microsoft Dynamics based, NAR-endorsed,
   medium to large), **Rapattoni Magic+** (50+ years, claims about 80% NAR market share), **Tangilla** (newer,
   "M1-native", automation-first), **iMIS** (general enterprise AMS, $7,200+/year) and **AgentBook** (small to
   medium, website builder). GrowthZone appears in the pricing appendix.
2. A gap analysis against an *assumed* basic Django/Wagtail MVP (member CRUD, manual dues, basic events, Wagtail
   site, admin). It is not a review of existing code; there was none.
3. Short specifications for the critical gaps (M1/NRDS, Code of Ethics, license validation, dues billing).
4. A 60-week roadmap in five phases, pricing ideas, recommended technology, risks.
5. Appendices: competitor pricing, the NAR compliance calendar, the reports associations expect.

## Feature areas (12) and what the market treats as required

| # | Area | Required or critical in the matrix | Important / nice to have |
|---|---|---|---|
| 1 | Member/contact management | 360° member view, multiple associations per member, NRDS ID (critical), office/broker hierarchy, custom fields, Excel import, designations (GRI, ABR) | duplicate merge; photos, address validation |
| 2 | Money and dues | automated dues billing (critical), NAR eCommerce (critical), proration, autopay, late fees, split NAR/state/local billing, payment reconciliation, RPAC donations | ACH, QuickBooks link; deferred revenue |
| 3 | NRDS/M1 | M1 API, two-way sync, POE data management (all critical), NRDS check on application, education record sync | |
| 4 | Events and education | events and registration, CE credit tracking (critical), CE certificates, class scheduling, course requirements, transcripts, virtual events | instructors, waitlists; iCal |
| 5 | Compliance | Code of Ethics tracking and cycles (critical), state license tracking (critical), auto-suspension, license expiry alerts, Fair Housing cycle, letters of good standing | ethics complaints, arbitration cases |
| 6 | Committees | rosters, positions, terms | attendance; volunteers, committee applications |
| 7 | Communication | email campaigns, templates, merge fields, segments, unsubscribe | analytics, scheduling; SMS |
| 8 | Member portal | self-service profile, online dues, event registration, CE certificates, payment history, invoices | broker portal, SSO |
| 9 | Reporting | membership and financial reports, dashboards, CSV/Excel export, PDF | custom report builder; scheduled reports |
| 10 | Website/CMS | member directory | Find a REALTOR® search, forms builder; integrated CMS, blog |
| 11 | Integrations | MLS, Supra and SentriLock lockboxes | public API, webhooks/Zapier; LMS |
| 12 | Automation | automated renewals, payment reminders, license and COE reminders | auto-suspension/reinstatement; provisioning, workflow builder |

## The gap list (47 items in three tiers)

- **Critical, C-01 to C-08** (cannot sell without): M1/NRDS integration, Code of Ethics tracking, state license
  validation, dues billing automation, NAR eCommerce / payment gateway, suspension logic, office/broker hierarchy, CE
  credit tracking.
- **Important, I-01 to I-18** (feature parity): MLS integration, lockbox integration, member portal, broker portal,
  designations, RPAC, letters of good standing, committees, Fair Housing tracking, email analytics, scheduled
  reports, QuickBooks, proration, multiple associations per member, API/webhooks, member directory, online
  applications with NRDS check, SSO.
- **Nice to have, N-01 to N-15** (differentiators): AI, mobile apps, ethics case management, government affairs,
  volunteers, LMS, address validation, duplicate merge, SMS, QR check-in, elections, store, workflow builder, forums,
  managing several associations in one system.

(The tiers as printed hold 8 + 18 + 15 = 41 items, not the 47 the summary claims.)

## Compliance calendar it gives (NAR)

| When | Requirement |
|---|---|
| January 1 | annual dues due; members who missed Code of Ethics training are suspended |
| March 1 | still missing COE: membership terminated |
| March 31 | M1 data must be current for NAR dues reconciliation |
| Within 1 year of joining | new member COE training |
| Every 3 years | COE cycle (2.5 hours; current cycle 2025-2027); Fair Housing on the same cycle |

## Its recommendations

- Target small associations (under 500 members) first: incumbents are overpriced and overbuilt for them.
- Flat pricing ($149-249/month), no setup fee, every feature included.
- Differentiate on modern architecture, simple pricing, fast setup (incumbents take 90-120 days) and a built-in CMS.
- Stack: Celery + Redis for jobs, Stripe, SendGrid or Postmark, a per-state license adapter, WeasyPrint for PDFs,
  Elasticsearch or Algolia for search, Celery Beat for schedules.
- Apply for NAR M1 API access early (approval takes weeks); pick the first states for license APIs; set up Stripe.
- Data model: Person + Office + Role = Relationship (Tangilla's approach).
- Risks: M1 access denied or slow (fallback: partner with an NRDS-compliant vendor), no state license API (manual
  entry), price pressure, scope creep.
- Roadmap: v1.0 MVP (weeks 1-16: M1 sync, COE, dues, Stripe, office hierarchy, suspension, manual licenses), v1.1
  parity (17-32), v1.2 integrations (33-44: license APIs, MLS, lockboxes, public API), v2.0 (45-60: broker portal,
  Fair Housing, applications, QuickBooks, SSO, reports, multi-association), v2.1+ differentiators.

## Expected reports (Appendix C)

- Membership: active roster, new members by date range, terminated, by status, by office, unreported licensees.
- Financial: dues receivable aging, payment history, bill run summary, RPAC contributions, revenue by category.
- Compliance: COE completion status, COE non-compliant list, license expiry, Fair Housing status, letters of good
  standing in batch.
- Education: class roster, CE credits by member (transcript), course revenue, instructor activity.

## How far to trust it

The research is a useful map of the market, but it is a secondary source (it cites LinkedIn and GrowthZone pages).
Before any of it becomes a requirement, check these against primary sources:

| Claim | Why check | Check in session |
|---|---|---|
| COE rules: 2.5 hours per 3-year cycle, suspension Jan 1, termination Mar 1, new members within a year | NAR policy changes; the exact sanctions are in the NAR Policy Manual and may be set by each association | 4, 8 |
| Fair Housing training on the same cycle | the M1 schema has a `MEMBER_FAIR_HOUSING` table with cycle numbers, so it is real; the rule details are not in the research | 8 |
| M1 sync: OAuth2, "10-minute intervals minimum", March 31 reconciliation | needs NAR's own M1 API documentation, which we do not have | 8 |
| How a vendor gets M1 access, and whether each association needs its own credentials | decides whether a self-installed open-source copy can sync with NAR at all | 1, 8 |
| NAR eCommerce: what it is and how dues splits flow | listed as critical with no detail | 5, 8 |
| State license APIs exist for CA, TX, FL | varies by state, often a bulk file rather than an API | 8 |
| Market share, prices, "Tangilla first" | marketing claims; affect positioning only | 1 |
| 47 gaps | the tiers list 41 | none needed |

**Session 8 update:** NAR's M1 Developers Guide (kept with the owner's `mock_one` mock server; the newest mock is in `frankenmock`) settles the M1 sync
row: Basic auth, not OAuth2; 600 calls per minute; changes come in through the SUB queue. Access and eCommerce are
still unavailable; the owner's earlier plan in `frankenmock` describes eCommerce's External Interface (hosted
checkout, splits across up to 6 accounts). See [`10-realtor-layer.md`](10-realtor-layer.md).

The "Assumed MVP" in Part 2 is the research author's guess at a basic app. Our scope is set by our own sessions, not
by that list.
