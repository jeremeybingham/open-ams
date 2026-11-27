# Decision log

One entry per decision, newest last. A decision is changed by a new entry that supersedes it ("Supersedes D-00NN");
the old entry stays and gets "Superseded by D-00NN" added to its status. Questions still open live in the session
documents in `plan/`, not here.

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
| D-0013 | 2026-11-27 | Repository private until plan and skeleton; keep the name open-ams for now | owner | accepted |
| D-0014 | 2026-11-27 | English only but translatable; US only without hard-coding the US | owner | accepted |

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
