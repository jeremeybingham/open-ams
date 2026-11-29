# What a competitive AMS needs, and what we must plan for

Session 0 analysis (2026-11-27). Sources: the research ([`01-research-summary.md`](01-research-summary.md)), the M1
schema in the repo, and general knowledge of association software. These are findings to discuss, not decisions;
decisions go in [`../decisions.md`](../decisions.md).

## 1. What associations actually buy

A feature list does not win the sale on its own: every incumbent has most of the features. What wins it:

1. **The compliance basics work without fuss.** For a REALTOR® association that means keeping NRDS/M1 correct as
   the Point of Entry (POE), Code of Ethics and Fair Housing cycles, licenses and the dues split. If any of these
   breaks, the association is in trouble with NAR. This is the price of entry, not a differentiator.
2. **Staff get through renewal season faster.** Most associations have 1 to 10 staff. The product is judged in
   November to March: bill run, reminders, payments, reconciliation, suspensions, reinstatements. Bulk actions,
   saved lists, clear queues of "things that need a person" and an audit trail matter more than any single feature.
3. **Members can do everything on a phone.** Agents pay dues, register for classes, download certificates and
   update their profile from a phone. The portal must be mobile-first, not a shrunk desktop page.
4. **The money adds up.** Invoices, payments, refunds, credits, the split between NAR, state and local, remittance to
   the state and NAR, and the match from processor payouts to bank deposits. The bookkeeper must trust the numbers
   that go into QuickBooks. This is where the accountant's input is essential.
5. **Switching is cheap and safe.** The biggest barrier is the move from the current system: data export from
   RAMCO, Rapattoni or Tangilla, cleanup, a parallel run, timing outside renewal season. Fast, safe import is a
   feature in its own right. For REALTOR® associations, M1 itself can seed the member, office and education data.
6. **Trust.** Backups, uptime, security, a clear privacy story, and with a hosted option something like SOC 2 later.
   Open source adds one advantage nobody else has: the association owns its data and its software, with no lock-in.
7. **It connects to everything else.** Accounting, payments, email marketing, MLS, lockboxes, LMS, SSO into other
   vendors' sites, Zapier. A documented API and webhooks turn "missing feature" into "use the tool you like".
8. **Staff can change settings without a developer.** Custom fields, membership types, dues schedules, email
   templates, requirement rules, forms. But a general workflow builder is a trap for a small team (the research
   rates it "high" effort and "nice to have"); fixed workflows with settings come first.

## 2. What is particular to an open-source AMS

- **Installing and upgrading must be easy.** One command to start on a single server, documented upgrades, database
  migrations that never need a manual fix, a demo with invented data.
- **Extension points must be stable.** Layers and outside plugins depend on them, so they need versioning and a
  deprecation policy, like a public API.
- **Licensing shapes the business.** The license decides whether a competitor can host a closed copy, and whether a
  future hosted service by the owner can include parts that are not open (session 1).
- **The NAR relationship is uncertain.** NAR grants M1 API access to vendors and associations; we do not know whether
  it would grant it to an open-source project, to each association that installs it, or to neither. The realtor
  layer has to be designed so that M1 is one adapter, and so that it is still useful (with M1 import and export
  files, or a partner vendor) before access exists. The research lists the fallback "partner with an existing
  NRDS-compliant vendor".
- **"REALTOR®" is a NAR trademark.** The realtor layer, docs and screens need to use it correctly, and the product
  name must not suggest NAR endorsement.

## 3. What "scalable" really means here

Data volume is small. The largest associations have about 55,000 members; with offices, invoices, events and history
that is a few million rows, which one PostgreSQL server handles without effort. So scale for open-ams means:

- **Many associations on shared hardware** (the possible hosted option): tenant isolation, per-tenant settings,
  domains and websites, noisy neighbours, per-tenant backup and restore, upgrades for all tenants at once.
- **Peaks:** renewal-season bill runs, bulk email, everybody paying dues in the last week of December, M1 sync after
  a NAR-wide change.
- **Availability:** a hosted service needs more than one app server, a database with failover and zero-downtime
  deploys. That, not data size, is the reason for Kubernetes.
- **The same code on both:** one container image and one settings model, run with Docker Compose on one server or with
  a Helm chart on Kubernetes. No feature may depend on Kubernetes.

## 4. Modules: the proposed core, and what else is needed

The proposed core modules are people, groups, accounting, events, memberships and requirements tracking. The research
features also need shared **platform** pieces. Proposed split (to settle in sessions 2 and 3):

| Kind | Piece | What it does | Research areas it covers |
|---|---|---|---|
| Core module | **People** (and organizations) | persons, organizations (offices, companies), contact points, relationships with roles and dates, duplicates and merge | 1 |
| Core module | **Groups** | committees, boards, chapters, interest groups; positions, terms, attendance | 6 |
| Core module | **Memberships** | membership types, applications and approval, status lifecycle, terms, renewals, dues schedules, proration | 1, 2, 12 |
| Core module | **Requirements tracking** | requirement rules (hours per cycle, valid license, dues paid), evidence, status, reminders, consequences such as suspension | 5, 12 |
| Core module | **Events** (and education) | events, classes, registration, tickets, waitlists, instructors, check-in, credits, certificates, transcripts | 4 |
| Core module | **Accounting** (thin) | invoices, payments, refunds, credits, the split to other bodies, export or sync to the accounting package; no general ledger | 2 |
| Platform | Identity and access | logins, MFA, SSO in and out, roles, permission by object (a broker sees their office) and by field (M1 access codes) | 8, 11 |
| Platform | Communications | transactional email, templates, notification preferences, unsubscribe; hand-off to an email marketing tool | 7 |
| Platform | Payments | gateway interface (Stripe first), stored payment methods, autopay, ACH | 2 |
| Platform | Portal and website | member self-service; Wagtail site, directory, forms, members-only pages | 8, 10 |
| Platform | Reporting and export | standard reports, saved lists, CSV/Excel/PDF, letters and certificates | 9 |
| Platform | Integrations | REST API, webhooks, import/export framework, outside-service adapters | 11 |
| Platform | History and audit | who changed what and when, on every record | (implied everywhere) |
| Platform | Settings and custom fields | per-association settings, custom fields, code lists | 1 |
| Layer | **REALTOR® associations** | M1/NRDS sync, POE rules, NRDS ID, offices and Designated REALTOR®, COE and Fair Housing rules, licenses, designations, RPAC, MLS and lockbox adapters, Find a REALTOR | 3, 5, 11 |

Placement questions for later sessions: are offices organizations in People or something the realtor layer adds?
Is education part of Events or its own module? Is the dues split core (many federated associations have it) or
realtor-only? The proposed answers are in the session plan.

## 5. Federation is a core concept, not a realtor quirk

REALTOR® associations sit in a hierarchy (NAR, state, local) and one member can belong to several locals (primary and
secondary). Many other industries are the same: national societies with chapters, state bar sections, unions with
locals. If the core models **one association that knows about parent and sibling bodies**, with primary and
secondary memberships and dues collected for other bodies, the realtor layer becomes mostly data and adapters. This is
proposed as a core design rule for session 3.

## 6. The realtor layer, read from the M1 schema

The M1 schema in the repo has 21 record types: member (72 fields) and its child records (secondary memberships,
addresses, emails, phones, designations, certifications, COE, Fair Housing, education, education level, dues
payments, demographics, languages, military service, fields of business, ISC affiliations, MLS), offices, office
secondaries and associations. Things it tells us for planning:

- **Field-level rights are part of the data.** Every field has an access code: member-only, POE, system, state or
  licensing body, ISC, regional MLS, NAR only. Our permission system needs field-level rules, at least in this layer.
- **Child tables everywhere.** Emails, phones and addresses are separate records with types and preferences. The core
  People model should work the same way.
- **Conditional rules by member type.** REALTOR® and REALTOR® Associate members need an office, a license and a
  business email; affiliates do not. Validation depends on the membership type.
- **NAR's limits differ from storage sizes** (first name 12 characters, last name 30, only 17 for mail). We store full
  names and check M1 limits when sending.
- **The schema is SQL Server and NAR's view.** It is the format to sync with, not our internal model. We map to it in
  the layer; the core keeps its own clean model.

## 7. What we must plan for (feeds the sessions)

| # | Topic | Why it cannot wait | Session |
|---|---|---|---|
| 1 | License, governance, hosted option | changes what can be built and sold, and who may contribute | 1 |
| 2 | One association per database, or many | the hosted option needs it; very hard to add later | 1, 2 |
| 3 | First release scope and target user | stops the 60-week roadmap from becoming the plan by default | 1, 10 |
| 4 | Stack and runtime choices | every module depends on them | 2 |
| 5 | Layer and extension mechanism, custom fields | decides how the realtor layer plugs in | 3 |
| 6 | People, organizations, groups, federation model | everything else references it | 3 |
| 7 | Membership lifecycle and requirement rules | the compliance core | 4 |
| 8 | Money flow and the accounting hand-off | needs the accountant; mistakes are costly | 5 |
| 9 | Events, education, communications | most visible features for members | 6 |
| 10 | Staff UI, portal, website, reporting | how the product feels; Wagtail's role | 7 |
| 11 | NAR access, M1 sync without credentials, licenses | biggest outside risk | 8 |
| 12 | Deployment, security, privacy, backups, testing | needed before any real data | 9 |
| 13 | Data import from incumbents | the switching barrier (section 1, item 5) | 3, 8, 10 |
