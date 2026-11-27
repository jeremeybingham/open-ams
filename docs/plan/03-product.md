# Product: vision, users, scope, license and tenancy

Session 1, 2026-11-27. The one-page product definition everyone builds against. Questions are from
[`00-plan-for-the-plan.md`](00-plan-for-the-plan.md) section "Session 1"; the owner accepted every proposed answer.
Decisions D-0008 to D-0014 in [`../decisions.md`](../decisions.md).

## What open-ams is (1.1)

**Open-source AMS for small and mid-size associations, with a complete REALTOR® association layer.**

It keeps the member record, groups and committees, memberships and dues, requirements such as education hours and
licenses, events and classes, a member portal and a website. It hands money to the association's accounting package
instead of being one. The REALTOR® layer adds what a local or state REALTOR® association needs: NAR M1/NRDS data,
Code of Ethics and Fair Housing cycles, licenses and the dues split.

## Who uses it (1.2)

| User | What they do | Priority |
|---|---|---|
| Association staff: executive, membership, accounting, education | run renewals, bill runs, applications, events, reports, the books hand-off | **first**: every design choice is judged by their day, above all in renewal season |
| Members | pay dues, register, download certificates, update their profile, mostly on a phone | second |
| Brokers and office managers | see and pay for their office's agents | second |
| Volunteers on committees | see their committee, its members and documents | third |
| The public | the website, the member directory, event pages | third |

## Size (1.3)

Comfortable from **100 to 10,000 members**; still works at **50,000** (the largest associations, about 55,000) on
bigger hardware. Performance targets and test data in later sessions use these sizes.

## Out of scope (1.4)

open-ams does not build these; it connects to tools that do:

- a general ledger (accounting is a thin layer over QuickBooks, Sage 50 or similar, D-0006);
- an email marketing engine (transactional email yes; bulk campaigns hand off, question 6.9);
- an LMS (courses are taught elsewhere; open-ams records classes, credits and certificates);
- native mobile apps for app stores: there is no separate app, because the sites themselves work on phones and
  tablets (see "Phones and tablets" below);
- a general workflow builder (fixed workflows with settings);
- forums or a community platform.

A later decision can move one of these in; until then a request for one is answered with an integration.

## Phones and tablets

No separate mobile app, but every part of open-ams is usable on a handheld device:

- **Member portal and public website:** designed for the phone first, then scaled up to desktop. Everything a member
  does (pay dues, register, download a certificate, update a profile) works comfortably on a phone.
- **Staff back office:** designed for a desktop screen, where the heavy work happens (bill runs, queues, reports), but
  responsive, so staff can look up a member, check someone in at an event or approve an item from a phone or tablet.
- The portal can later be made installable to a phone's home screen (a web app manifest) without an app store.

## License and contributions (1.5, 1.6)

- The application is licensed **AGPL-3.0** (`LICENSE` at the repo root). Anyone may run, change and host it; anyone
  who offers a changed copy to users over a network must publish their changes. A competitor cannot host a closed
  copy.
- Everything stays open, including the owner's possible hosted service. Contributions use the **Developer Certificate
  of Origin** (a `Signed-off-by:` line on each commit, `git commit -s`), not a contributor agreement. Without a CLA
  the project cannot later relicense contributors' code or sell closed parts of it; that is accepted. If a closed
  part ever becomes likely, it is decided again before outside contributions arrive.
- Still to settle when code arrives (session 2 or 10): the license header on source files, and how separately
  published layers or plugins are licensed (AGPL as well, or a looser license for plugin interfaces).

For comparison: [Tendenci](https://github.com/tendenci/tendenci), the existing open-source AMS, is also Python and
Django and still active (last push 2026-11-25). Its license is GPL-based (GitHub reports it as a non-standard file;
check the text before quoting it). It is the nearest open-source competitor and worth a look in session 3 for its
data model and in session 10 for what users ask of it.

## Tenancy (1.7, 1.8)

**One install per association.** Each association gets its own PostgreSQL database and its own app containers.
Several databases can share one PostgreSQL server, and several installs can share one machine or one Kubernetes
cluster.

- The code has no tenant concept: no tenant column, no schema switching. That keeps every query simple and rules out
  one association seeing another's data through a missed filter.
- Each association can be backed up, restored, upgraded, moved or deleted on its own.
- The possible hosted service is an operations layer (provisioning, upgrades across installs, monitoring), planned in
  session 9, not a feature of the application.
- The cost: more processes per association than a shared install, and an upgrade runs once per install. At the
  number of associations a hosted service would start with, that is acceptable; session 2 confirms the memory
  footprint per install.
- A group of locals run by one staff (research N-15) is not tenancy. If needed it is covered by the federation model
  in session 3 (one install, several chapters or boards inside it).

## Repository and name (1.9, 1.10)

- The repository stays **private** until the plan is finished and a working skeleton exists, then goes public
  (question 10.6 sets the date).
- The name **open-ams** stays for now. Check on 2026-11-27 (GitHub and web search): no association software uses it.
  Near clashes: "OpenAMS", an open-source filament system for 3D printers (OpenAMSOrg on GitHub, unrelated field), and
  "OpenAM", an access-management product (ForgeRock, now Wren). Neither is a block, but both make search harder.
  Check again before going public, including a US trademark search; the name must not suggest NAR endorsement
  (`02` section 2).

## Languages and countries (1.11, 1.12)

- **English only** at first, but every user-facing string is marked for translation from the first line of code
  (Django's `gettext`), so a translation can be added later without rewriting templates.
- **United States only** at first: US addresses and states, USD, US tax and payment rules. Nothing may hard-code the
  US where a setting would do (country on addresses, currency per install, time zone per install), so Canada (CREA)
  or another country can be added later.

## What success looks like in a year (1.13)

**One association could run on open-ams for a full renewal cycle**: bill run, reminders, payments, the hand-off to
accounting, suspensions and reinstatements, with members using the portal. Session 10 turns this into the first
release's contents.

## Open questions

None left open by the owner in this session. Carried to later sessions:

| Question | Session | Proposed default |
|---|---|---|
| Source-file license headers; license of separately published layers and plugins | 2 or 10 | SPDX header `AGPL-3.0-or-later` on every file; layers in this repo AGPL too |
| Memory and process footprint of one install (for the one-install-per-association model) | 2 | measure on the skeleton |
| How the DCO sign-off is checked | 10 | a CI check on pull requests |
| Trademark search for the name | 10, before going public | owner |
