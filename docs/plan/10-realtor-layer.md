# REALTOR® layer

Session 8, 2026-11-27. What the `open_ams_realtor` layer adds on top of the core, and how M1 work goes ahead without
NAR access. Questions are from [`00-plan-for-the-plan.md`](00-plan-for-the-plan.md) section "Session 8". The owner
accepted every proposed answer. The owner answered the two homework questions: **there is no M1 access, and there
won't be for now** (8.1); **NAR eCommerce is a standard payment portal like Stripe that we will support, also without
access for now** (8.9). The owner also pointed to their own M1 mock server and sync prototypes (below). Decisions D-0082 to
D-0093 in [`../decisions.md`](../decisions.md).

Builds on D-0005 (no M1 access), D-0016 (layer package), D-0025 (extension points), D-0029 (federation), D-0032
(import), D-0035 (no ranking in the core), D-0039 to D-0042 (requirement rules, evidence, sanctions, credentials),
D-0049 and D-0054 (money for other bodies, eCommerce), D-0051 (proration), D-0059 (credits), D-0066 (topics), D-0069 (queue), D-0070 (catalogue), D-0075 (broker
portal), D-0076 (directory), D-0079 (SSO out), D-0081 (published reports).

Read for this session: `M1_Schema_Complete.md`, `m1_schema.json`, research C-01 to C-03, I-01, I-02, I-05, I-06,
I-09, and the "How far to trust it" table in [`01-research-summary.md`](01-research-summary.md).

## What we found out

### The owner's M1 repositories

The owner has three private repositories (not public) from February 2026, three stages of one earlier project (checked
2026-11-27):

| Repository | What it is | Tests |
|---|---|---|
| `mock_one` (2026-02-05) | Flask and SQLite mock of the M1 API | 26 pass on Python 3.12; fail on 3.13 (SQLAlchemy pinned to 2.0.23) |
| `mock1_sync_mvp` (2026-02-05 to 07) | Django app that pulls M1 members and offices into M1-shaped local models | 51 pass |
| `frankenmock` (2026-02-07 to 10) | both of the above in one docker-compose, each a newer version | 21 pass, 30 fail: a missing migration for three `local_modified` fields |

**`frankenmock` is the latest and holds the others.** Its `mock1_server` is `mock_one` plus member email and phone
GET and PATCH, member search by local association, a `/health` check and a Dockerfile; the owner's unversioned local
copy is the same as it.

- **The mock covers:** Member, Office and Association reads (`/Member/{id}`, `/Member/Full/{id}`,
  `/Member/prime/{id}`), searches (`POST /Member/Search`, `/Office/Search`), creating records (`POST /Member/Full`,
  `/Office/Full`), PATCH updates, member emails and phones, DELETE of designations, certifications and COE records,
  Basic auth per POE, access-code permissions and seed data generated with Faker. It ships a Postman collection.
- **It does not cover:** the SUB queue (the change feed), data extracts, Fair Housing, education, demographics and
  dues payment records, or rate limiting. It uses `pip` and `requirements.txt` and has no license file.
- **`frankenmock/sync_mvp`** adds pushing to M1 (`mock1_sync_mvp` only pulls): signals mark local changes, a push
  service sends them, a failed push becomes a conflict for staff, and every run is logged; M1 credentials are stored
  encrypted. Its models copy M1's shape (a `Person` with M1 fields) on Django 4.2 with Celery, unlike our Person +
  `RealtorProfile` on the core (D-0083), so it is **reference code** for the M1 client, pull, push and conflict
  handling, not a base.
- **`mock_one/docs/` holds the bigger find:** chapters of NAR's **M1 Developers Guide** (introduction,
  authentication, GET/POST/PATCH/DELETE services, search, data extracts, SUB queue, reference codes, error messages,
  field descriptions), with dates up to January 2026. They answer most of the M1 questions the research left open
  (below). They are NAR's text, so they are **not copied into this repository**: our notes on them are in our own
  words, and the guide stays with the mock.
- **`frankenmock/sync_mvp/Association_RMS_Technical_Plan_v3.md`**, an earlier plan for a Django/Wagtail association
  system, has a section on NAR eCommerce's External Interface (summarised under 8.9). Its source document is not in
  the repositories.

**Use:** `frankenmock`'s `mock1_server` becomes the base of the mock M1 server in 8.2. It needs an upgrade (current
SQLAlchemy, `uv`, a license) and the missing pieces (SUB queue, data extracts, Fair Housing and education, dues
payments, the rate limit). It stays a **separate repository and a development tool**: it is not shipped with
open-ams, and open-ams tests run against it as a container.

### The M1 API, from the developers guide

These facts replace guesses in the research (`01`, "How far to trust it"). Check them again when access is granted.

| Topic | What the guide says | Research said |
|---|---|---|
| Authentication | HTTP Basic with credentials NAR issues per POE, different for test and production, changed from time to time | OAuth2 |
| Base address | `https://test.m1gateway.realtor/ext/...` for test; production given with access | not known |
| Rate limit | 600 calls per 60 seconds per user ID | "10-minute intervals minimum" |
| Updates | PATCH with a `test` value (must equal the current value, else 400) and a `replace` value per field, so a GET comes first. Null and empty string are both possible; the test must match whichever is stored | not known |
| Change feed (inbound) | The **SUB queue**: an Azure Service Bus queue per POE, listen-only key. Changes by anyone else (state, MLS, ISC, the member, NAR's COE and Fair Housing courses, eCommerce invoicing) publish there as JSON in the schema's record layout. A member change sends only the changed fields; contact records publish alone. Our own API changes do not echo back | "two-way sync" |
| Old queues | The CDB IN and REPLY queues were turned off on 2024-05-31; all AMSs must use the APIs | not known |
| Bulk | **Data extracts**: a request returns a file ID, the file is fetched later; members and offices of an association, with optional COE, education and dues payment files; schedules can be set up | not known |
| Who may do what | POE kinds: local, state, regional MLS, ISC. Field access codes as in `M1_Schema_Complete.md` | access codes |

Still not known: how a vendor or an association applies for credentials, what it costs, and whether a self-installed
copy can hold its own credentials. That is why the sync is built behind an adapter (8.2).

### NAR rules (checked 2026-11-27)

From association pages and NAR pages; the NAR Policy Manual and the Code of Ethics and Arbitration Manual
themselves were not reached. Every date and amount below is a **setting**, checked again before the layer is built.

- **COE:** 2.5 hours per three-year cycle; cycle 8 runs 2025-01-01 to 2027-12-31 (M1 cycle numbers 6, 7, 8 and
  `NEW`; course codes COEC for existing members and COEN for new members). A member who misses the cycle is
  suspended for January and February and terminated on March 1. Emeritus members are exempt. Some associations
  charge a reinstatement fee.
- **Fair Housing training:** on the same timeline as COE since 2025; M1 has its own `MEMBER_FAIR_HOUSING` record.
- **Designated REALTOR® dues:** each firm names one principal (the DR), who is responsible for the firm's dues.
  NAR's dues obligation counts the licensees affiliated with the DR's firm who are not members; the DR certifies the
  list, and state associations can give locals lists of unreported licensees. Referral licensees in a separate
  limited-function referral office (LFRO) are exempt, identified in writing at least once a year.
- **RPAC:** federal law bars corporate money in a PAC and allows soliciting only the "solicitable class" (members;
  not corporate affiliates). Contributions are voluntary and are never dues. Associations may collect them on the
  dues bill and must forward them quickly (NAR advises weekly; an older article says 10 days, or 30 days under $50).
  Records for contributions over $50: amount, date, name and address. State laws add to this.
- **REALTOR® marks:** NAR, its members and its member boards hold a licence to use the marks under the Membership
  Marks Manual. "REALTOR®" is a membership mark, never all lowercase, never with descriptive words. The manual says
  nothing about software; questions go to NAR's legal team (trademark@nar.realtor).

## How M1 work proceeds without access (8.1, 8.2)

The layer talks to M1 only through an **`M1Adapter`** interface with three implementations:

1. **File adapter:** imports and exports files in M1's layouts through the core import framework (D-0032),
   including NAR data extract files. With this an association can start from its own extract and check
   reconciliation without the API.
2. **Mock adapter:** the API client pointed at the mock M1 server (from `frankenmock`). Used in tests, in CI and in the
   demo data.
3. **API adapter:** the same client pointed at NAR's test or production address with real credentials. Written
   against the guide and the mock; switched on when access exists.

The API client and the mock follow the guide: Basic auth, GET before PATCH, test/replace pairs, the 600-per-minute
rate limit shared by every job of the install, and the documented error bodies. The SUB queue listener uses the Azure
Service Bus client as an **optional dependency** of the layer (D-0020: PostgreSQL stays the only required service);
the mock offers the same queue through a small stand-in, so tests need no Azure.

## Mapping (8.3)

| M1 record | open-ams |
|---|---|
| `MEMBER` | Person + `RealtorProfile` (NRDS ID, M1 fields with no core home) + Membership (type mapped from the member type, status from A/I/P, D-0036) |
| `MEMBER_SECONDARY` | a second Membership with another association; primary/secondary on the layer's `RealtorMembership` (D-0035) |
| `MEMBER_ADDRESS`, `_EMAIL`, `_PHONE` | core contact points; M1 type codes mapped to core types |
| `MEMBER_DESIGNATION`, `_CERTIFICATION` | core credentials, source M1, read-only for us (access code 6) |
| `MEMBER_COE`, `MEMBER_FAIR_HOUSING`, `MEMBER_EDUCATION` | requirement evidence, source M1 or event attendance (D-0040) |
| `MEMBER_DUES_PAYMENT` | layer record linked to the core invoice lines and remittances it covers (D-0049) |
| Demographics, languages, military service, education level | layer profile fields; sensitive, permissions in session 9 |
| `OFFICE` | Organization (kind office) + `OfficeProfile`; main office as parent; DR as a Relationship role |
| `OFFICE_SECONDARY` | Relationship between the office and another association, with status and the non-member salesperson count |
| `ASSOCIATION` | Organization (kind association) in the federation tree (D-0029); leadership as Relationships |

Every M1 record keeps its M1 keys and `LastChangedBy` / `LastChangedDateTime` on the layer record, so sync can tell
whose change is newer.

## Field rights from the access codes (8.4)

The layer declares, per mapped field, its M1 access code. That gives:

- **Code 2 (member):** the member may edit it in the portal; staff may edit it on the member's request.
- **Code 3 (POE):** staff of the primary association edit it; a secondary association's staff see it read-only.
- **Codes 4 to 8 (system, state or licence authority, ISC, regional MLS, NAR):** read-only in open-ams; they change
  only through inbound sync.

The rules are data on the layer's field list and are applied by the field-level permission mechanism that session 9
defines. Fields not sent to M1 follow the normal core permissions.

## Sync design (8.5)

- **Outbound:** core signals (person changed, merged, membership status changed, payment received, evidence added)
  create **outbound items**, one per M1 record, coalesced while waiting. A job sends them in order per member: GET,
  build the PATCH test/replace pairs (or POST for a new record), send, store the response. Retries with backoff on
  network errors and 5xx; a failed `test` (someone changed the value in M1) is a **conflict**, not a retry.
- **Inbound:** the SUB queue listener (or the file adapter) writes each message to an **inbound item**, then applies
  it under the field rights: the owner of a field (by access code) wins. A change to a field we own that differs from
  ours is a **conflict**.
- **Conflicts** go to the staff "needs attention" queue (D-0069) with both values; staff choose, and the choice is
  sent or applied.
- **Every exchange is logged** (request, response, who, when, outcome) as a catalogue source (D-0070), so staff can
  report on sync problems.
- **Reconciliation:** a scheduled data extract (or an uploaded extract file) is compared with our records; the
  differences report covers members, offices, COE, Fair Housing and dues. It is used before NAR's dues reconciliation
  (the research names March 31; check it).

## COE and Fair Housing (8.6)

Two requirement rules of the "course in a cycle" type (D-0039) on fixed cycles, with settings: hours (2.5), cycle
dates (cycle 8: 2025 to 2027), the new-member window, exempt membership types (Emeritus), the sanction schedule
(suspend January 1, terminate March 1, staff-confirmed batches, D-0041) and an optional reinstatement fee. Course
completions from our events become evidence (D-0059) and are sent to M1 with course code COEC or COEN and the cycle
number; completions from NAR's own courses arrive by the SUB queue. Each rule's dates are checked against NAR's
current policy text before the layer is built.

## State licenses (8.7)

A licence is a core credential (D-0042) with state, number, type and expiry. Manual entry first. Later, one state's
public licensee file is the pattern for a **credential check adapter** (bulk file, matched by licence number and
name, differences sent to the staff queue). The state is chosen when a pilot association appears.

## Offices and Designated REALTORS® (8.8)

- Offices are Organizations of kind office; a branch's parent is its main office; firms are the top of each tree.
- One **Designated REALTOR®** per firm, as a Relationship role with dates; the DR has the broker portal role (D-0075)
  for the firm and its offices.
- **DR dues:** the DR certifies the firm's licensees once a year in the portal (or staff upload the list, or a state
  association's unreported-licensee list arrives through import). The layer compares licensees with members; the
  bill run adds a **non-member licensee** line per unreported licensee to the DR's invoice (the price is a setting).
  Licensees in an LFRO named by the DR are exempt. A report lists the counts per firm and their changes over the
  year; when a licensee joins later in the year, the setting decides whether the DR line is credited.
- The non-member salesperson count is sent to M1 on the office record.

## Dues split and NAR eCommerce (8.9)

- **Dues products:** local dues (income), state and national dues (collected for the state association and NAR, held
  as liabilities, D-0049). NAR's own proration of national dues is a layer proration rule (D-0051). Remittance dates
  per body are layer settings.
- **NAR eCommerce is a payment gateway adapter** in `open_ams.payments`, beside Stripe (owner's answer). A member pays
  on NAR's hosted checkout page; the payment is split at source into the local, state and national accounts, and the
  adapter records the state and national shares as **remittances settled by the processor** (D-0049), so the
  liabilities clear without a cheque. Card data never touches our servers (D-0052).
- **What the earlier plan says about eCommerce** (`frankenmock`'s technical plan, February 2026; its NAR source
  is not in the repositories, so confirm with NAR's External Interface guide when access comes):
  - NAR's REALTOR® Electronic Commerce Network has an **External Interface** over HTTPS, with test and production
    addresses. Credentials (an association user ID and password) come from NAR through **poesupport@nar.realtor**;
    production also needs a signed eCommerce agreement and bank accounts set up by NAR. Transaction IDs use a
    4-digit prefix NAR assigns.
  - One payment can be **split across up to 6 associations or bank accounts**; the parts must add up to the total,
    the payment is marked as a member invoice with a billing year, and the association must turn on "dues split".
  - **Hosted checkout** (`payform.realtors.org`, can be framed, supports Apple Pay) takes the card on NAR's page and
    returns the result to a return URL on our server; a JavaScript tokenizer is the other option. The direct
    interface takes raw card numbers, so **we use only hosted checkout (or the tokenizer), never the direct card
    calls** (D-0052).
  - It also offers authorise-then-settle, saved payment profiles for recurring payments (with a signed authorisation
    on file) and eChecks through TeleCheck (with required agreement wording).
- eCommerce invoicing records also arrive through the M1 SUB queue as dues payment records; they are matched to our
  invoices like a processor report.
- **No access yet:** the adapter is designed now and built when access exists. Until then an association uses Stripe
  (or cheques) and remits by hand; the remittance reports from session 5 cover that.
- Provisional like the rest of money (accountant review of `07-money.md`).

## MLS and lockbox (8.10)

Regional MLSs and lockbox vendors (Supra, SentriLock) mostly need to know who is an active member in good standing.
They get it from a **published report** with a scoped token or a webhook push (D-0081), or through **SSO** (D-0079).
The MLS ID fields from M1 are layer fields (access code 7, read-only). Real vendor adapters wait for a pilot.

## RPAC (8.11)

- An RPAC contribution is a **donation product collected for others** (the state association's PAC), never income,
  with its own liability account.
- It can appear as an **optional line on the dues invoice**, always separate from dues and clearly voluntary, with a
  disclosure text (a setting).
- **Personal funds only:** an RPAC line cannot be paid by an organization's payment (a firm or a broker paying for
  agents) or put on an organization's invoice.
- **Solicitable class:** only membership types marked as solicitable are offered the line (REALTOR® and REALTOR®
  Associate members by default; affiliates not).
- **Forwarding:** a remittance schedule per body (weekly by default) and a report of contributions not yet forwarded.
- **Donor records:** name, address, employer and occupation (asked above a threshold, a setting), amount and date;
  a donor report per period for the PAC's filings, and major investor levels as a report on totals.
- The federal and state rules are checked again before RPAC is built.

## Find a REALTOR® and the marks (8.12)

- The layer adds a **Find a REALTOR®** search to the directory (D-0076): name, office, city, designations, languages
  and fields of business, only for active members who have not opted out.
- **Designations** are shown from the credentials (source M1).
- **The marks:** open-ams uses "REALTOR®" only in the layer, about REALTOR® associations and members, as the manual
  allows (the ® symbol, correct capitals, no descriptive words). The project's own name and logo never include the
  marks or suggest NAR's endorsement. Before going public, the owner asks NAR's legal team about software use.

## Ethics complaints and arbitration (8.13)

Later (research N-03). Until then the layer keeps only a restricted note type and a "has an open case" flag on the
member page, so staff can record that a case exists without its details.

## What the layer registers

| Extension point (D-0025) | The REALTOR® layer adds |
|---|---|
| Extra models | `RealtorProfile`, `RealtorMembership`, `OfficeProfile`, M1 records, outbound and inbound items, exchange log, DR certifications, RPAC donor details |
| Membership types and status mapping | REALTOR®, REALTOR® Associate, Affiliate, Emeritus and others from the M1 codes; A/I/P mapping |
| Application checks | NRDS lookup by member search; licence present |
| Requirement rule settings | COE and Fair Housing |
| Credential types and adapters | state licence; designations and certifications (source M1) |
| Billing | dues products, NAR proration rule, DR dues lines, RPAC product, eCommerce gateway adapter |
| Catalogue sources and reports | M1 exchanges and conflicts, reconciliation, COE and Fair Housing status, unreported licensees, RPAC |
| Queue sources | M1 conflicts and failed sends, DR certifications due, reconciliation differences |
| Member page, search, portal | NRDS panel, NRDS ID search, DR certification page, Find a REALTOR® |
| Topics | M1's stop-email and office stop-mail flags mapped onto subscription topics (D-0066) |

## Open questions

None left open by the owner in this session. Carried:

| Question | Session | Proposed default |
|---|---|---|
| How a vendor or association gets M1 and eCommerce credentials; whether a self-installed copy can hold its own | when access appears | owner's homework; the adapters let either answer fit |
| Field-level permission mechanism that applies the access codes | 9 | defined in session 9 |
| Sensitive M1 fields (demographics, military service, birth date) | 9 | permission-restricted; stored only when used |
| NAR Policy Manual text for COE, Fair Housing, DR dues and reconciliation dates | build | checked before the layer is built |
| Where the upgraded mock lives and its license | 10 | its own repository (from `frankenmock`'s `mock1_server`), AGPL-3.0 or MIT; NAR's guide kept private with it |
| Which state's licence file first | pilot | the pilot's state |
| Order of layer work in the roadmap | 10 | mock and file adapter, mapping and import, COE/Fair Housing, offices and DR, dues products; eCommerce and the API adapter when access exists |
