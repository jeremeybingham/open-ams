# Memberships and requirements tracking

Session 4, 2026-11-27. The membership lifecycle, and a general requirement engine that the REALTOR® layer fills in.
Questions are from [`00-plan-for-the-plan.md`](00-plan-for-the-plan.md) section "Session 4". The owner accepted every
proposed answer as refined during the session, with one change: **primary and secondary memberships are not a core
concept** (4.1b). Decisions D-0034 to D-0043 in [`../decisions.md`](../decisions.md).

Builds on D-0024 (modules depend downward), D-0025 (layers extend through extension points), D-0029 (federation,
membership holders; partly superseded here), D-0033 (code lists) and D-0019 (jobs).

Read for this session: research C-02 (Code of Ethics tracking), C-06 (suspension logic), I-17 (online applications),
Appendix B (NAR compliance calendar); the M1 `MEMBER` status codes and the `MEMBER_COE` table.

## Membership types (4.1)

A **membership type** is data, per association (D-0033); layers add their own types (REALTOR®, REALTOR® Associate,
Affiliate) through the registry (D-0025). A type carries:

- code, label, description, active flag, order;
- **holder kind:** person, organization, or either (D-0029);
- the **term rule** and **grace period** (4.3);
- **eligibility checks:** named checks run when a membership of this type is applied for, granted or renewed. The
  core offers simple ones (age, holds another membership type, holds a credential type); layers register more (the
  REALTOR® layer: a real estate license and an office);
- the **requirements** that apply to holders (4.5);
- **benefits as flags:** portal access, directory listing, member prices, voting; layers may add flags;
- a link to its **fee**: prices and billing are designed in session 5.

Built in #68 (`open_ams.memberships`): how checks, benefits and layer types are stored is D-0153, memberships
D-0154, term dates D-0155 and the type screens D-0156.

## Memberships in other associations (4.1b)

The core does not assume that membership works the way REALTOR® membership does.

- A membership records **which association it is with**: an Organization of kind "association" (D-0029). By default
  that is this install's association; a membership with another body (a member's state or national association, a
  sister association) can be recorded too, for reference and reporting.
- A person or organization may hold **any number of memberships**, of the same or different types, here or elsewhere.
  The core sets no ranking among them and no limit.
- **Primary and secondary** membership, and any rules about them (only one primary, who bills whom, which
  association is the point of entry), belong to the **industry layer**. A layer adds them through its own model
  linked to the membership (for example a `RealtorMembership` with a primary flag) and its own checks (eligibility
  checks and a membership validation hook). The core only needs the hooks to exist.
- This supersedes the "primary or secondary" part of D-0029 (D-0035).

## Lifecycle (4.2)

States are code (D-0033): a fixed set, with labels staff may rename.

| State | Meaning |
|---|---|
| applied | an application is in progress (4.4) |
| rejected, withdrawn | the application ended without membership |
| provisional | admitted with conditions still open (orientation, a probation period) |
| active | a member in good order |
| suspended | membership held back for a reason (a requirement, non-payment, a sanction); can return to active |
| lapsed | the term ended and was not renewed after the grace period |
| terminated | ended by the association |
| resigned | ended by the member |
| deceased | ended by death |

- **Allowed moves** are a table in code (for example active → suspended, suspended → active, lapsed → active,
  terminated → active). **Reinstatement** is a move back to active, with the reinstatement date recorded, not a
  separate state.
- **Every move** goes through one service function, whoever makes it: staff, a scheduled job, an import, a layer. It
  checks the move is allowed and writes a **status change** row: from, to, reason code (a code list), note, who made
  it, when it takes effect. This sits beside the full change history (D-0021).
- Moves can be **dated ahead**: a suspension prepared in December takes effect on January 1; a job applies it.
- Each move sends a signal (D-0025), so layers can react (the REALTOR® layer sends M1 an update).
- Layers **map their own status codes** onto the core states through the registry (M1: A = active, I = inactive for
  several core states, P = provisional). The core never stores an industry's codes on its own tables.
- Built in #69: `open_ams.memberships.lifecycle` and `batches`; the details are D-0157 to D-0162.

## Terms and grace (4.3)

- Each type uses either a **calendar term** (all memberships renew on a fixed date, for example January 1) or an
  **anniversary term** (renews on the join date), with a term length (normally one year).
- Each type has a **grace period** in days. During grace the membership stays active and is marked **renewal due**;
  when grace ends without renewal, a job moves it to lapsed.
- Each term is a **child row** of the membership (start, end, how it was granted), so billing (session 5) can link an
  invoice to the term it pays for. Proration of a partial first term is session 5.
- Built in #182 (D-0200): staff add a membership (starting as applied, provisional or active, with its first term)
  and a term (joined, renewed, reinstated or entered by staff) by hand, and correct a term's dates while nothing
  links to it; a failed eligibility check is a warning staff override with a note kept on the term. The membership
  importer keeps historic statuses, end dates and terms as given (granted "imported"), without checks or moves; a
  matched membership whose status differs is an error row.

## Applications (4.4)

- An **online application form** per membership type: the person's details, the type's custom fields (D-0026) and the
  answers the type asks for.
- **Payment** is taken with the application (session 5 designs how).
- **One staff approval step** by default. A type may add **checklist steps** from settings (orientation attended,
  board approval, documents received); each is ticked by staff or by an event (an orientation class attended).
- A member who is admitted with steps still open is **provisional**; finishing the steps makes them active.
- **Application checks** registered by layers run on submission and again before approval: the REALTOR® layer checks
  NRDS for an existing member ID and the license (I-17). A failed check is shown to staff; it does not reject the
  application on its own.
- Applications show up in the staff work queue (session 7). *(Settled in session 7, D-0069.)*
- *(Built in #71, D-0164: persons only, for a member who already has a login; payment comes with v0.4.)*
- *(Built in #183, D-0201: a newcomer applies at `/join/<type>/` with a code sent to their email and gets a login;
  staff can start an application for a person, who finishes it in the portal, or submit it for them.)*

## Requirement rules (4.5)

A general engine: **built-in rule types with settings, no rule language.** Layers register more rule types
(D-0025).

| Rule type (core) | Settings |
|---|---|
| Credit hours in a cycle | credit type (CE, ethics, fair housing...), hours, cycle |
| A named course completed in a cycle | evidence kind, cycle |
| A valid credential | credential type, region (optional) |
| A document on file | document kind, how long it stays valid |
| Paid | registered by the billing module (session 5); requirements sit below billing (D-0024), so billing registers it |

- **Cycles:** either **fixed periods** (2025–2027, then 2028–2030: the NAR pattern) or **rolling** from the join date
  or from the last completion.
- **New-member window:** a rule may give new members their own deadline, a number of days after joining (NAR: within
  one year), and say whether something done in that window also counts for the current cycle.
- **Where rules apply:** a rule is attached to membership types; it applies to everyone holding one of those types.
- **Exemptions:** per type (for example a life or emeritus type) or per person, with a reason, a date range and who
  granted it.
- **Status:** for each person, rule and cycle the engine stores a **requirement status**: met, due (with the
  deadline), overdue, exempt. It is recalculated when evidence, membership or exemptions change, and once a night.
  Reports and the staff queue read the stored status; they do not recalculate.
- *(Built in #74, D-0167: `open_ams.requirements` (`rules.py`, `engine.py`); reminders came with #75 (D-0168),
  "paid" comes in v0.4.)*

## Evidence (4.6)

- One **evidence** record: person, kind (a code list: course, credit type), hours, completion date, **source** (event
  attendance, staff entry, import, outside sync such as M1, member submission), who entered it, an optional file,
  and a link to what created it (the event registration, the import).
- **Who can enter it:** staff with permission; the events module (session 6) creates it from attendance; imports and
  layer adapters create it with their source recorded.
- **Members may submit** evidence of outside courses with a file; it counts only after staff approve it.
- *(Built in #73, D-0166: `open_ams.requirements`; evidence from events comes in v0.6.)*

## Consequences (4.7)

Each rule has a **schedule**:

- **Reminders** before the deadline (default 90, 60 and 30 days, set per rule) and after it, sent **automatically**
  through the notification system (session 6).
- **Sanctions** on set dates after the deadline (suspend, then terminate; dates are settings on the rule). On each
  date a job **prepares a batch** of the memberships affected; **staff review and confirm** it, and only then do the
  status moves happen (dated as the rule says). Nothing is suspended or terminated without a person confirming.
- When an overdue requirement becomes met, **reinstatement is suggested** in the staff work queue.
- The NAR dates (suspend January 1 for the first two months, terminate March 1) are **settings in the REALTOR®
  layer**, not in the core.
- *(Built in #75, D-0168: `open_ams.requirements.consequences`; sanction days are counted after the deadline, and a
  calendar date for the REALTOR® layer comes in v0.7.)*

## Credentials (4.8)

- A core **credential** record: person, **type** (a code list: license, designation, certification), issuer (an
  Organization or a name), number, **region** (state or province, optional), issue and expiry dates, status, source,
  and **when it was last checked** and against what.
- Designations (GRI, ABR, CRS) and real estate licenses are credentials.
- Expiry alerts use the same reminder schedule as requirements; "a valid credential" is a rule type (4.5).
- **Checks with outside issuers** (a state licence board, a designation body) are **adapters** that layers provide.
  Manual entry always works.
- *(Built in #72, D-0165: `open_ams.requirements`; expiry reminders built in #75, D-0168.)*

## Letters of good standing and certificates (4.9)

- Generated from **templates** (HTML to PDF with WeasyPrint, D-0023): letters of good standing, membership
  certificates, requirement completion certificates.
- A member can get one **in the portal**; staff can produce them **in batches**.
- **Good standing** means: an active membership, no overdue requirement, no overdue balance; layers can add checks
  through the registry.
- Each document has a **check code** and a **public check page** that confirms it is real: the name, the document
  type, the date and whether it was valid then. It shows nothing more.
- *(Built in #76, D-0169: `open_ams.documents`; billing adds "no overdue balance" in v0.4.)*

## What this means for the REALTOR® layer

| REALTOR® need | Core piece |
|---|---|
| Member types R, RA, Affiliate | membership types with layer eligibility checks |
| Primary/secondary association, point of entry | layer model linked to Membership, with its own rules (4.1b) |
| M1 status A / I / P | layer mapping onto core states |
| COE every 3 years (2.5 hours), new members within a year | "course in a cycle" rule, fixed cycles, new-member window |
| Fair Housing training on the same cycle (since 2025) | a second rule on the same cycle |
| Suspension in January and February, termination March 1 | rule sanction schedule, staff-confirmed batches |
| NRDS check on application (I-17) | application check registered by the layer |
| State license | credential, with a state adapter later |
| COE and education records to and from M1 | evidence with source "M1"; signals queue updates |

**Checked 2026-11-27** (association pages and NAR's fair housing page): the COE cycle is 2025–2027 with 2.5 hours;
Fair Housing training is required on the same cycle from 2025; a member who misses the cycle is suspended for
January and February and terminated from March 1. Associations word the details differently; session 8 checks the
NAR Policy Manual itself before the dates go into the layer.

## Open questions

None left open by the owner in this session. Carried to later sessions:

| Question | Session | Proposed default |
|---|---|---|
| Fees per type, proration, late fees, how payment at application works | 5 | per type, linked to a term |
| The "paid" rule type and overdue balance in good standing | 5 | registered by billing |
| Reminder sending and member notification preferences | 6 | one notification system |
| Evidence from event attendance and CE credits | 6 | events create evidence |
| Staff work queue: applications, sanction batches, reinstatement suggestions | 7 | one "needs attention" queue |
| Primary/secondary rules, point of entry, NAR dates from the Policy Manual | 8 | in the REALTOR® layer |
| Who may confirm sanctions and see credentials | 9 | permissions |
