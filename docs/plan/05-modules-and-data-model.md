# Modules, layers and the people/groups data model

Session 3, 2026-11-27. How modules and layers fit together, and the shape of the central records. Questions are from
[`00-plan-for-the-plan.md`](00-plan-for-the-plan.md) section "Session 3"; the owner accepted every proposed answer,
including the refinements made during the session from reading the M1 schema. Decisions D-0024 to D-0033 in
[`../decisions.md`](../decisions.md).

Builds on D-0012 (one install per association), D-0016 (one repo, core plus layer packages) and D-0021 (pghistory,
integer keys plus UUIDs).

## Modules (3.1)

A **module** is one Django app inside `open_ams`, with its own models, settings, permissions and templates.
Dependencies only point downward:

```
            events      billing / accounting
                 \         /
               requirements
                    |
               memberships
                    |
                  groups
                    |
                  people            (bottom: depends on nothing but the platform)
   ---------------------------------------------------
   platform: core (settings, custom fields, code lists, extension registry), jobs, import, history
```

- A module may import from modules below it and from the platform, never from modules above or beside it. A module
  that needs to react to something above it listens to a signal or uses a registry (3.2).
- **import-linter** contracts check this in `tools/check.sh`: the layer order of the core modules, and that
  `open_ams` never imports `open_ams_realtor` (D-0016).
- The exact order of events, billing and accounting is set when sessions 5 and 6 define them; the rule (downward only,
  checked by a test) is fixed now. *(Settled in session 6, D-0056: billing below events, accounting above
  billing, communications in the platform.)*

## Layers and extension points (3.2)

A **layer** is a separate package (the first is `open_ams_realtor`) made of one or more Django apps. It extends the
core only through these documented extension points, and **never edits core tables** (no migrations on core
models, no monkey-patching):

| Extension point | Example from the REALTOR® layer |
|---|---|
| Extra models linked one-to-one (or many-to-one) to core records | `RealtorProfile` → Person (NRDS ID, primary association); `OfficeProfile` → Organization |
| Registry: membership types | REALTOR®, REALTOR® Associate, Affiliate, with their own validation (license, office, business email) |
| Registry: requirement rule types | COE training in the cycle, Fair Housing training, valid license |
| Registry: reports | M1 reconciliation, RPAC contributions |
| Registry: import mappings | M1 member, office and association files |
| Registry: member page panels and menu items | an NRDS panel on the member page; an "M1 sync" menu item |
| Signals for lifecycle events | person merged, membership status changed, payment received → queue an M1 update |
| Template overrides | the directory card shows designations |

- The registry works like Wagtail hooks: the core defines named hooks in one module (`open_ams.core.hooks`), a layer
  registers functions or classes in its `AppConfig.ready()`. The core calls whatever is registered; it never names a
  layer.
- Each extension point is documented when it is built; a layer uses nothing else. If a layer needs something new, the
  core gets a new extension point.

## Custom fields (3.3)

- A `custom` JSON field on each record that staff can extend (Person, Organization, Group, Membership, Event
  registration and so on), plus a **field definitions** table: record kind, key, label, type (text, number, date,
  choice, yes/no), choices, required, help text, who may see and edit it, order.
- Values are validated against the definitions when saved through a form, an import or the API.
- A GIN index on the JSON field; a definition marked "searchable" or "filterable" may add an expression index.
- Custom fields are for what one association adds without code. Anything a layer needs is a real column on the
  layer's own model (3.2).

## People (3.4, 3.5)

```
Person ──< Relationship >── Organization ──(parent)── Organization
  │            role, dates,        │
  │            primary flag        │  kind: company, office, association, other
  │                                │
  ├──< EmailAddress >──────────────┤   one row per item; exactly one owner set
  ├──< Phone >─────────────────────┤   type, preferred flag, opt-outs
  └──< Address >───────────────────┘
```

- **Person:** names in full (prefix, given, middle, family, suffix, preferred name), birth date and other personal
  fields as needed, member number (D-0021), UUID, custom fields. No length limits from outside systems: the REALTOR®
  layer checks NAR's limits only when it sends data to M1.
- **Organization:** name, kind, optional **parent** organization (a branch office points to its main office), UUID,
  custom fields.
- **Relationship:** a person, an organization, a role (from a code list: employee, broker of record, designated
  REALTOR®, office manager, owner and so on), start and end dates, a primary flag (the person's main office). History
  is kept: a move to another office ends one relationship and starts another.
- **Contact points:** `EmailAddress`, `Phone` and `Address` are child tables. Each row belongs to a person **or** an
  organization (two nullable foreign keys with a database check that exactly one is set). Each has a type (home,
  business, mailing and so on), a preferred flag (one preferred per owner and type group, enforced by a partial unique
  index), and the opt-out flags that later sessions need (no mail, no calls, no texts). Addresses do not assume the
  US (D-0014).
- Sensitive personal data (demographics, military service) and who may see each field are planned in session 9.

## Groups (3.6)

- One generic **Group** with a type from a code list (committee, board, chapter, interest group, task force and so
  on), an optional parent group, active dates and a visibility setting.
- **Group membership:** a person, a group, a **position** (chair, vice chair, member, staff liaison; a code list), a
  term with start and end dates. A person can hold several positions over time; past terms stay.
- Only persons are group members. Offices and companies are Organizations (3.4), not groups.
- Staff screens and API (#186, D-0204): list, group page with the roster on a date, add and edit, add a person, give,
  correct and end a position, end a membership in the group; terms are ended, never deleted.
- Attendance at group meetings comes with events (session 6).

## Federation (3.7)

Federation is a core concept, not a realtor quirk (`02` section 5):

- Parent and sibling associations are **Organizations of kind "association"**, with the parent link used for the
  hierarchy (national → state → local).
- A setting names which association record is **this install** (D-0012: one install, one association).
- A membership says whether it is the person's **primary** or **secondary** membership, and with which association;
  session 4 defines the details. *(Changed in session 4: primary/secondary moved to the layers, D-0035; see
  [`06-memberships-and-requirements.md`](06-memberships-and-requirements.md).)*
- Dues collected on behalf of other bodies (state, national) are part of billing: session 5.

## Who holds a membership (3.8)

A membership belongs to a **person or an organization** (company memberships for trade associations, office
memberships). Household and family memberships are not planned now; added if a user needs them.

## Duplicates and merge (3.9)

- **Finding:** matching rules flag likely pairs for staff: similar names (trigram similarity, `pg_trgm`), the same
  email, the same phone, the same license or member number. Rules and thresholds are settings. Flags come from a
  scheduled job and from imports; nothing is merged automatically.
- **Merging:** staff with the merge permission pick the surviving record and, field by field, which values to keep.
  Child records (contact points, relationships, memberships, invoices, registrations) move to the survivor, except a
  contact point the survivor already has, which is dropped (D-0209).
- **History:** both records' change histories stay readable on the survivor; the merge itself is recorded (who, when,
  which values were chosen). The losing record's **UUID redirects** to the survivor, so outside links, API clients
  and imports still find it.
- A merge sends a signal (3.2) so layers can react (the REALTOR® layer reports it to M1).

## Logins (3.10)

- Not every person is a user. A Person has **at most one** Django user, linked one-to-one; many persons never log in.
- Users log in with their **email address** (a custom user model from the first migration, so it never has to change).
- Staff are persons too: a staff member has a Person record and a user with staff permissions.
- MFA, SSO and API client accounts are planned in session 9.

## Import (3.11)

- **One import framework** for everything: incumbents' exports (CSV, Excel), M1 files, event lists.
- Steps: upload → map columns to fields (a saved mapping can be reused; layers register ready-made mappings) → **test
  run** that writes nothing and shows what would be created, updated, skipped or flagged as a duplicate → run as a
  background job (D-0019) → a report that staff can download.
- Records are matched by UUID, member number or a chosen key; every import is recorded and its changes are in the
  history (D-0021).
- Built early, because every new user starts with an import. Whether it is built on django-import-export is decided
  when it is built.
  *(Built in #20 without it, as the platform app `open_ams.imports`; details in D-0136. Staff screens for every step
  and the history of runs: #184, D-0202.)*

## Code lists (3.12)

- Lists staff may change are **data**: member types, statuses shown to members, event types, group types, positions,
  relationship roles, contact types. Each is a table with a code, a label, an order and an active flag; layers add
  their own entries through a data migration or a fixture.
- Lists that drive logic are **code** (Python enums) with labels that staff may rename: membership lifecycle states,
  requirement rule types, payment states. Staff can change the words but not the meaning.

## What this means for the REALTOR® layer

From the M1 schema (`02` section 6):

| M1 | open-ams |
|---|---|
| Member | Person + `RealtorProfile` (NRDS ID, M1 fields with no core home) + Membership |
| Member Secondary | a secondary Membership with another association |
| Member Address / Email / Phone | core contact points; M1 type codes map to core contact types |
| Office | Organization (kind office) + `OfficeProfile`; main office = parent |
| Office Secondary | an Organization relationship with another association (session 8 details) |
| Association | Organization (kind association), hierarchy by parent |
| Designations, Certifications | core credentials (session 4, 4.8) |
| COE, Fair Housing, Education | requirement evidence (session 4) |
| Dues Payment | billing (session 5) |
| Demographics, Languages, Military | layer profile or custom fields; privacy in session 9 |

The mapping in detail is session 8's job; this table only checks that the core model leaves room for it.

## Open questions

None left open by the owner in this session. Carried to later sessions:

| Question | Session | Proposed default |
|---|---|---|
| Field-level permissions (M1 access codes) and record-level permissions (a broker sees their office) | 9 | a permission layer over the model, defined in session 9 |
| Sensitive personal data: demographics, military service, birth dates | 9 | stored only when needed, shown only with a permission |
| Exact order of events, billing and accounting in the module stack | 5, 6 | downward-only rule fixed now |
| Primary and secondary membership details | 4 | a field on the membership *(session 4: left to layers, D-0035)* |
| Dues collected for other bodies | 5 | part of billing |
| django-import-export as the import base | build | decided when the importer is built *(#20: not used, our own on `csv` and openpyxl, D-0136)* |
| Household and family memberships | later | only when a user needs them |
