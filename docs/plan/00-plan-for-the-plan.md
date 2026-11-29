# Plan for the plan

Started 2026-11-27 (session 0). This document lists the questions to settle, session by session, before we write the
detailed plan and start building. Each session goes through its questions with the owner, writes one output
document in `docs/plan/`, and records the answers in [`../decisions.md`](../decisions.md).

Background reading: [`01-research-summary.md`](01-research-summary.md) (what the research says, and which claims to
check) and [`02-what-a-competitive-ams-needs.md`](02-what-a-competitive-ams-needs.md) (what the product needs to
succeed and what must be planned early).

## How each session works

1. Read this section, the documents it names and the decisions so far.
2. Go through the questions. Each has a **proposed** answer so the session can move fast; the owner accepts,
   changes or leaves it open.
3. Write the output document (`docs/plan/NN-topic.md`): decisions with reasons, open questions with their proposed
   defaults, and anything to check before building.
4. Add decisions to `docs/decisions.md`, tick the session off in the table below, open one PR.

Proposed answers are starting points, not decisions. Where a question needs outside facts (NAR policy, prices,
versions), the session checks them first.

## Already decided (session 0)

From the owner's brief and answers on 2026-11-27 (D-0001 to D-0007 in the decision log):

- Django, PostgreSQL, Wagtail for the website/CMS. Modular: core modules plus industry layers; the first layer is
  REALTOR® associations, using the M1 schema in the repo.
- Main model: open source that each association installs and runs. A hosted service for several associations on
  shared hardware is a possible later deployment option, not the only one, so the design must not rule it out.
- Runs on one capable server for a small association; Kubernetes for anything bigger.
- Plan for a generic association; no specific pilot yet.
- No NAR M1 access for now: M1 work is built against the schema.
- Integrate with existing tools instead of replacing them. Accounting is a thin layer over QuickBooks, Sage 50
  (formerly Peachtree) or similar; the owner's accountant helps with that session.
- Planning documents are markdown in `docs/`, decisions in a numbered log.

## Sessions

| # | Topic | Output | Status |
|---|---|---|---|
| 0 | Plan for the plan, research summary, needs analysis | `00`, `01`, `02`, `decisions.md` | done 2026-11-27 |
| 1 | Product: vision, users, scope, license, tenancy | `03-product.md` | done 2026-11-27 |
| 2 | Architecture and stack | `04-architecture.md` | done 2026-11-27 |
| 3 | Modules, layers and the people/groups data model | `05-modules-and-data-model.md` | done 2026-11-27 |
| 4 | Memberships and requirements tracking | `06-memberships-and-requirements.md` | done 2026-11-27 |
| 5 | Money: billing, payments, accounting hand-off (with the accountant) | `07-money.md` | provisional 2026-11-27 (accountant review pending) |
| 6 | Events, education and communications | `08-events-and-communications.md` | done 2026-11-27 |
| 7 | Staff UI, member portal, website and reporting | `09-experience-and-reporting.md` | done 2026-11-27 |
| 8 | REALTOR® layer | `10-realtor-layer.md` | done 2026-11-27 |
| 9 | Deployment, security, privacy and operations | `11-operations.md` | done 2026-11-27 |
| 10 | Roadmap and first release | `12-roadmap.md`, GitHub issues | done 2026-11-27 |

Order: 1 and 2 first, because everything depends on them. 3 before 4 to 8. Session 5 can move to suit the
accountant. Session 8 can come earlier if NAR access news arrives. Sessions 9 and 10 last.

---

## Session 1: Product, scope, license and tenancy

**Goal:** a one-page product definition everyone builds against.
**Read first:** `02` sections 1, 2 and 3; research "Strategic Positioning".

| # | Question | Proposed answer |
|---|---|---|
| 1.1 | In one sentence, what is open-ams and for whom? | "Open-source AMS for small and mid-size associations, with a complete REALTOR® association layer." |
| 1.2 | Who are the users, and whose day matters most? | Association staff (executive, membership, accounting, education), members, brokers/office managers, volunteers on committees, the public (directory, website). Staff first. |
| 1.3 | What size of association do we design for? | Comfortable from 100 to 10,000 members; works at 50,000 on bigger hardware. |
| 1.4 | What is explicitly out of scope? | General ledger, email marketing engine, LMS, mobile apps, a workflow builder, forums. |
| 1.5 | Which license? AGPL-3.0 (a host must publish changes), GPL-3.0, or Apache-2.0/MIT (anyone may close a fork)? | AGPL-3.0 for the application, so a competitor cannot host a closed copy. Decide with 1.6. |
| 1.6 | Will the owner's possible hosted service include anything closed? If so, a contributor agreement (CLA) is needed to keep that option. | Keep everything open; use the DCO (a sign-off line, no CLA). Revisit only if a closed part becomes likely. |
| 1.7 | Tenancy: one association per database, or many in one? Options: (a) one install per association, many installs on shared hardware; (b) one database, a tenant column on every row; (c) one schema per tenant (django-tenants). | (a): each association gets its own database (several can share a PostgreSQL server) and its own app containers. Simplest code, strong isolation, per-tenant backup; the hosted option is an operations layer, not a code feature. Confirm in session 2. |
| 1.8 | Is a group of associations in one install needed (several locals run by one staff, research N-15)? | Not as tenancy. Covered by the federation model (session 3) if needed. |
| 1.9 | Repository public now, or at the first release? | Private until the plan and a working skeleton exist, then public. |
| 1.10 | Project name: keep "open-ams"? Check for clashes. | Keep for now; check before going public. |
| 1.11 | Languages: US English only, or translatable from the start? | Mark all text for translation (cheap in Django) but ship English only. |
| 1.12 | Countries: US only? Canada (CREA) later? | US only; addresses, states and money in USD, without blocking other countries later. |
| 1.13 | What does success look like in a year? | One association could run on it for a full renewal cycle. |

## Session 2: Architecture and stack

**Goal:** the technical choices every module depends on.
**Read first:** decision on tenancy (1.7); research "Technical Architecture Recommendations".

| # | Question | Proposed answer |
|---|---|---|
| 2.1 | Django, Python and Wagtail versions, and the upgrade policy. | Current Python; Django and Wagtail on LTS releases (check the current ones), upgraded within six months of each new LTS. |
| 2.2 | Project layout: one Django project with core apps in one repo, layers as separate installable packages, or a monorepo with several packages? | One repo, one Python package `open_ams` with a Django app per module; the realtor layer as a second package in the same repo, installable alone. Split repos only when outside layers appear. |
| 2.3 | Staff back office: Django admin, Wagtail admin, or our own UI? | Wagtail admin as the one staff shell (it already exists for the CMS, has a good look and permissions), with our own views inside it for the heavy work (bill runs, queues, member page). No separate Django admin for staff. Prototype early to confirm. |
| 2.4 | Front-end technique for portal and staff pages: server-rendered templates with htmx, or a JavaScript app (React)? | Server-rendered with htmx and a little Alpine.js. One language, fast pages, no API needed just to render screens. |
| 2.5 | API style: Django REST Framework or Django Ninja; OpenAPI document; versioning. | Decide by prototype; both give OpenAPI. Versioned from the first public endpoint. |
| 2.6 | Background jobs and schedules: Celery + Redis (research), Django's built-in tasks interface with a database backend, or a PostgreSQL queue (Procrastinate)? | A PostgreSQL-backed queue, so a single server needs no Redis; behind Django's task interface so it can change. Check maturity in session. |
| 2.7 | Cache and sessions: Redis, or PostgreSQL and memory only? | Not required on a single server; optional Redis/Valkey for larger installs. |
| 2.8 | Search: PostgreSQL full-text (Wagtail has a database search backend), or OpenSearch/Algolia (research)? | PostgreSQL first; a search service only if a real limit shows up. |
| 2.9 | File storage: local disk or S3-compatible storage. | Django storage interface; local disk on one server, S3-compatible on Kubernetes. |
| 2.10 | PDFs (invoices, certificates, letters): WeasyPrint or another? | WeasyPrint (HTML templates). Note its system libraries in the container. |
| 2.11 | Change history: django-simple-history, django-pghistory (database triggers), or our own? | django-pghistory: catches every change, including bulk updates. |
| 2.12 | Money and dates: decimal type and rounding, time zones, fiscal years. | Decimal with 2 places, one currency per install, dates stored in UTC, association time zone for display and deadlines. |
| 2.13 | Primary keys: integers or UUIDs? Public IDs for members? | Integer keys inside, a separate readable member number, UUIDs where IDs leave the system (API, webhooks). |
| 2.14 | Code quality: ruff, type checking (mypy or pyright), pytest, coverage, browser tests (Playwright). | ruff, pytest with factories, Playwright for key journeys; type checking added once the base is settled. |
| 2.15 | Container image: base image, how static files are served. | One image for web and workers; WhiteNoise for static files; Caddy in front on a single server. |
| 2.16 | Does any of the research stack stay (Celery, Redis, Elasticsearch, SendGrid)? | Only where 2.6 to 2.8 find a need. |

## Session 3: Modules, layers and the people/groups data model

**Goal:** how modules and layers fit together, and the shape of the central records.
**Read first:** `02` sections 4 to 6; `M1_Schema_Complete.md`.

| # | Question | Proposed answer |
|---|---|---|
| 3.1 | What is a module? What may it depend on? | A Django app with its own models, settings and permissions; dependencies only downward (People at the bottom), checked by a test. |
| 3.2 | What is a layer, and how does it extend the core? Options: extra models linked one-to-one to core records; new membership types, requirement rules and reports registered through hooks; overridden templates. | All three, through a registry of extension points (in the style of Wagtail hooks). A layer never edits core tables. |
| 3.3 | Custom fields that staff add without code: a JSON field with a field definition table, or rows per value? | A JSON field per record plus a definitions table (type, label, rules), indexed where needed. |
| 3.4 | People model: one "party" table for persons and organizations, or separate tables? | Separate Person and Organization tables; a Relationship table joins them with a role and dates (the Person + Office + Role pattern from the research). |
| 3.5 | Contact data: child tables for emails, phones and addresses with types and a preferred flag (as in M1)? | Yes. |
| 3.6 | Groups: one generic Group (committee, board, chapter, interest group) with positions and terms? Are offices groups or organizations? | One generic Group with types. Offices and companies are Organizations. |
| 3.7 | Federation: does the core model parent and sibling associations, primary and secondary memberships and dues collected for other bodies? | Yes, in the core (`02` section 5). |
| 3.8 | Households, family or company memberships? | Memberships can belong to a person or an organization; households later if needed. |
| 3.9 | Duplicates and merge: how found, who merges, what happens to history? | Matching rules flag likely pairs for staff; a merge keeps both histories and records it. |
| 3.10 | Logins: is every person a user? | No. A person record may have one login; staff are persons too. |
| 3.11 | Import: one import framework (CSV/Excel with mapping, test run, report) used for incumbents' exports and M1 files? | Yes, built early, because every pilot starts with an import. |
| 3.12 | Which code lists are data (editable) and which are code? | Lists staff may change (member types, statuses, event types) are data; lists that drive logic are code with data labels. |

## Session 4: Memberships and requirements tracking

**Goal:** the membership lifecycle and a general requirement engine that the realtor layer fills in.
**Read first:** research C-02, C-06, I-17 and the compliance calendar; session 3 output.

| # | Question | Proposed answer |
|---|---|---|
| 4.1 | Membership types and what they carry (price, who may hold one, rules, benefits). | Data, per association; layers add types (REALTOR®, Associate, Affiliate). |
| 4.2 | Status lifecycle: applicant, provisional, active, suspended, terminated, reinstated, lapsed, deceased. Who and what may change status? | A fixed set of states with allowed moves; every move logged with a reason; layers map their own codes (M1 A/I/P). |
| 4.3 | Terms: calendar year, anniversary, or both? Grace periods? | Both, set per type; grace periods per type. |
| 4.4 | Applications: online form, payment with the application, approval steps, orientation. | Online form, payment at application, one approval step, optional extra steps from settings. |
| 4.5 | Requirement rules: built-in rule types with settings (hours in a cycle, a valid credential, a paid invoice, a document on file) or a rule language staff can write? | Built-in rule types with settings; layers add types. No rule language. |
| 4.6 | Evidence: what counts (course completion, staff entry, outside sync), and who can enter it? | All three, each with its source recorded. |
| 4.7 | Consequences: reminders (90/60/30 days), automatic suspension, termination; automatic or staff-confirmed? | Reminders automatic; suspensions prepared as a batch that staff confirm. |
| 4.8 | Credentials (licenses, designations, certifications) as a core concept with issuer, number, dates, status? | Yes, in the core; checks with outside issuers are layer adapters. |
| 4.9 | Letters of good standing and certificates: generated on request in the portal? | Yes, from templates, with a check code. |

## Session 5: Money (with the accountant)

**Goal:** what the AMS records about money, and what it hands to the accounting package.
**Read first:** research C-04, C-05, I-12, I-13; session 4 output. **Prepare:** questions for the accountant.

| # | Question | Proposed answer |
|---|---|---|
| 5.1 | Where does the AMS stop and the accounting package start? | The AMS keeps a customer ledger (invoices, payments, credits, refunds, balances by member) and posts summaries to the accounting package; the accounting package holds the general ledger. |
| 5.2 | Which packages first: QuickBooks Online, QuickBooks Desktop, Sage 50, Xero? File export or live connection? | The accountant decides. Proposed: a file export that any package can import, then a QuickBooks Online connection. |
| 5.3 | Detail sent: every invoice and payment, or daily summaries by account? | Daily summary journals by income account, with the detail available in reports. |
| 5.4 | Chart of accounts mapping: per product or fee type, set by staff. | Yes. |
| 5.5 | Dues collected for other bodies (state, NAR): income, or money held for others? How is remittance recorded? | Money held for others (liability) until remitted; remittance reports per body. Confirm with the accountant. |
| 5.6 | Deferred revenue (dues paid for next year). | Confirm with the accountant; the AMS records the service period on each invoice line so it can be done. |
| 5.7 | Bill runs: draft, review, send; proration rules; late fees. | Draft, review, send; proration by month; late fees set per type. |
| 5.8 | Payments: Stripe first, behind an interface? Cards, ACH, autopay, payment plans; who pays the fees? | Yes; hosted Stripe pages or fields only, so card numbers never touch our servers. |
| 5.9 | Cheques and cash entered by staff; batches for bank deposits. | Yes. |
| 5.10 | Matching processor payouts to bank deposits. | A payout report per deposit. |
| 5.11 | Refunds, credits, write-offs, voids: who may do them? | Role-based, all logged. |
| 5.12 | Sales tax on non-dues items (store, events)? | Out of scope at first; ask the accountant. (Changed: in scope, in the core, D-0055.) |
| 5.13 | NAR eCommerce: what it is and whether it replaces or adds to Stripe. | Research it before the session (also session 8). |

## Session 6: Events, education and communications

**Goal:** the event and class model, CE credits, and how the system talks to people.
**Read first:** research area 4 and 7; session 4 output.

| # | Question | Proposed answer |
|---|---|---|
| 6.1 | Events and classes: one model or two? | One Event model with types; classes are events that give credits. |
| 6.2 | Sessions, tracks, recurring events. | Multi-session events yes; recurrence later. |
| 6.3 | Registration: tickets, member and non-member prices, capacity, waitlist, guests, cancellations and refunds. | All, in the first events release except guests. |
| 6.4 | Credits: types (CE, COE, Fair Housing), hours, who approves, how they feed requirements. | Credits create evidence for requirement rules (session 4). |
| 6.5 | Check-in: QR code, staff list, self check-in. | QR and staff list. |
| 6.6 | Virtual events: Zoom/Teams links, attendance import. | Links and attendance import; no deep integration at first. |
| 6.7 | Instructors and sponsors. | Instructors as persons with a role; pay rates later. |
| 6.8 | Transactional email: which provider, through an adapter (django-anymail), domain setup (SPF, DKIM, DMARC), bounces. | django-anymail with any provider; bounce handling from the start. |
| 6.9 | Bulk email and newsletters: build, or sync segments to Mailchimp/Constant Contact? | Sync saved lists to the association's email tool (D-0006); send only transactional and small staff messages ourselves. |
| 6.10 | Notification preferences and unsubscribe rules (CAN-SPAM; NAR's stop-email flags). | One preference model used by every sender. |
| 6.11 | SMS. | Later, through an adapter. |
| 6.12 | Calendar feeds (iCal). | Yes, cheap. |

## Session 7: Staff UI, member portal, website and reporting

**Goal:** how the product feels and what each user sees.
**Read first:** research areas 8 to 10, Appendix C; session 2 decision 2.3.

| # | Question | Proposed answer |
|---|---|---|
| 7.1 | The staff member page: what is on it (the "360° view")? | Contact, memberships, money, requirements, events, groups, history, notes, tasks. Sketch it in the session. |
| 7.2 | Staff work queues: applications to approve, failed payments, bounced emails, requirement problems. | One "needs attention" queue view with filters. |
| 7.3 | Saved lists and segments: filters staff can save and reuse for reports, email sync and bulk actions. | Yes; the main reporting tool. |
| 7.4 | Standard reports: the Appendix C list first? | Yes. |
| 7.5 | Custom reports: a builder, or saved lists plus CSV plus an optional outside tool (Metabase) on a read-only database user? | The latter. |
| 7.6 | Dashboards: which numbers? | Members by status, renewals, money received, requirements at risk. |
| 7.7 | Portal: profile, dues, invoices, events, certificates, credentials, groups. Mobile first. | Yes. |
| 7.8 | Broker portal: office managers see and pay for their agents. | Yes, as a role in the portal; detail in session 8. |
| 7.9 | Website: Wagtail pages, member directory, members-only pages, forms. Is the website required, or optional for associations with their own site? | Optional module; portal and directory can be embedded or linked from an outside site. |
| 7.10 | Theming: how an association brands the portal and site. | Logo, colours and fonts in settings; full template overrides for those who want them. |
| 7.11 | Accessibility target. | WCAG 2.2 AA for portal and website. |
| 7.12 | Logins for members: email and password, magic link, Google/Microsoft, MFA. | django-allauth: email + password or magic link; MFA required for staff. |
| 7.13 | SSO out: the AMS as the login provider for other services (MLS, LMS) through OIDC or SAML. | Plan for it (OIDC first); build when a layer needs it. |

## Session 8: REALTOR® layer

**Goal:** what the layer adds, and how M1 work proceeds without NAR access.
**Read first:** `M1_Schema_Complete.md`, `m1_schema.json`, research C-01 to C-03, I-01, I-02, I-05, I-06, I-09;
the "How far to trust it" table in `01`. **Prepare:** facts about NAR's M1 API program, COE and Fair Housing rules,
state license data.

| # | Question | Proposed answer |
|---|---|---|
| 8.1 | How does a vendor or an association get M1 API access, and could an open-source project or each self-installing association get it? | Find out before the session; it decides 8.2. |
| 8.2 | Until access exists: a mock M1 server built from the schema, M1 file import/export, or partnering with an approved vendor? | Mock server plus file import/export; build the sync behind an adapter so the real API swaps in. |
| 8.3 | Mapping: which M1 records map to core records, which stay layer-only? | Member → Person + Membership; Office → Organization; Association → federation; education, COE, Fair Housing → evidence; designations, certifications → credentials; the rest layer-only. |
| 8.4 | Field-level rights from the M1 access codes: enforce in our UI (members edit only code 2 fields, etc.)? | Yes, through the field-level permissions from session 3. |
| 8.5 | Sync design: which side wins, conflict handling, outbound queue, retries, an audit trail of every exchange. | Outbound queue with retries; inbound changes applied by field rights; every exchange logged. |
| 8.6 | COE and Fair Housing as requirement rules: cycles, new-member window, suspension and termination dates (checked against NAR policy). | Rules with settings; dates checked against the NAR Policy Manual. |
| 8.7 | State licenses: which states first, API or bulk file, how often? | Manual entry first; one state's public data as the pattern. |
| 8.8 | Offices and Designated REALTORS®: office hierarchy, branch offices, DR dues for unreported licensees. | In scope; detail the "unreported licensees" rule. |
| 8.9 | Dues split (NAR, state, local) and NAR eCommerce. | From session 5 findings. |
| 8.10 | MLS and lockbox (Supra, SentriLock): what data flows, through what? | Status export or webhook first; real adapters when a pilot needs them. |
| 8.11 | RPAC: donations, the NAR reporting rules, disclosures. | A donation type with its own reports; check the rules. |
| 8.12 | Find a REALTOR® directory, designations display, trademark use. | In the layer; check the trademark rules. |
| 8.13 | Ethics complaints and arbitration cases. | Later (research N-03). |

## Session 9: Deployment, security, privacy and operations

**Goal:** how open-ams runs, from one server to Kubernetes, and how data is kept safe.
**Read first:** `02` section 3; decisions 1.7 and session 2.

| # | Question | Proposed answer |
|---|---|---|
| 9.1 | Single server: Docker Compose with app, worker, PostgreSQL and Caddy? Minimum size? | Yes; about 2 CPUs and 4 GB for a small association (check by load test). |
| 9.2 | Kubernetes: Helm chart; PostgreSQL managed by the cloud or by an operator (CloudNativePG)? | Helm chart; either database option, documented. |
| 9.3 | Hosted option on shared hardware: one namespace and database per association, shared PostgreSQL servers, one upgrade tool for all. | Yes, following 1.7 (a). |
| 9.4 | Backups and restore: tool (pgBackRest, WAL-G, or simple dumps on one server), point-in-time recovery, restore tests. | Dumps plus off-site copy on one server; WAL archiving on Kubernetes; a tested restore procedure. |
| 9.5 | Upgrades: migrations that run without downtime, release notes, supported upgrade paths. | Yes; never require a manual SQL step. |
| 9.6 | Monitoring: logs, metrics, error reports, uptime checks. | Structured logs, Prometheus metrics, a Sentry-compatible error service (optional). |
| 9.7 | Security: MFA for staff, password rules, session handling, rate limits, dependency and container scanning, a security policy for reports. | All, from the first release. |
| 9.8 | Personal data: which fields are sensitive (birth date, gender, demographics, military service), who may see them, encryption, retention and deletion rules, member data export. | List sensitive fields; restrict by permission; full-disk and backup encryption; a deletion and export procedure. |
| 9.9 | Payment card rules (PCI): keep card data off our servers entirely. | Yes (5.8). |
| 9.10 | Testing and CI: GitHub Actions, test database, browser tests, demo data, release builds. | Yes; invented demo data generator early. |
| 9.11 | Load target for renewal season. | Define with 1.3: e.g. 5,000 payments in a day on the minimum server. |
| 9.12 | For a hosted service: SOC 2 later? | Note only; not before there are customers. |

## Session 10: Roadmap and first release

**Goal:** turn the decisions into an ordered build plan with issues.
**Read first:** all session outputs.

| # | Question | Proposed answer |
|---|---|---|
| 10.1 | What is in the first release (v0.1), and for whom? | The skeleton everyone builds on: people, organizations, groups, import, memberships, staff UI, portal login, audit, deployment on one server. Then money, then events, then the realtor layer. |
| 10.2 | Milestones and their order. | From the decisions; compare with the research's 60-week roadmap. |
| 10.3 | Issue breakdown: one GitHub tracker issue per milestone, child issues per piece. | Yes. |
| 10.4 | Definition of done for a feature (tests, docs, demo data, migration). | Write it down. |
| 10.5 | When to look for a pilot association. | When money and memberships work end to end. |
| 10.6 | When to make the repository public. | From 1.9. |

---

## Things to find out before the sessions that need them

| What | Needed by | How |
|---|---|---|
| NAR M1 API program: who may apply, terms, sandbox, cost | sessions 1, 8 | NAR website and contacts; owner |
| NAR Policy Manual: COE and Fair Housing rules, sanctions, dates | sessions 4, 8 | NAR website |
| NAR eCommerce: what it is, how dues splits work | sessions 5, 8 | NAR, a state association |
| Current Django, Wagtail, Python releases and LTS dates | session 2 | release pages |
| Which accounting packages associations use, and the accountant's preference | session 5 | owner's accountant |
| State license data availability (start with 2 or 3 states) | session 8 | state regulator websites |
| A typical incumbent export format (RAMCO, Rapattoni, Tangilla) | session 3 | any association willing to share an invented sample |
