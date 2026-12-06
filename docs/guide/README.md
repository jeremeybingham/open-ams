# How-to guide

Step-by-step instructions for people who run open-ams: setting it up and doing everyday staff work. The plan and
the reasons behind the design are elsewhere ([`../README.md`](../README.md)); this guide only says how to do things.

**Status: first draft (Documentation milestone).** Text only. Each place where a screenshot will go is marked with a
**Screenshot** note and an ID, and every ID is listed in [Screenshots to take](#screenshots-to-take) below. The
screenshots come in the next pass.

Written against `main` after release 0.2.0 (the v0.3.1 staff admin polish included). Where a screen differs in an
older release, the page says so.

## Pages

| # | Page | For | What it covers |
|---|---|---|---|
| 1 | [Set up a demo system](01-demo-setup.md) | Anyone trying open-ams | A demo install with invented data, on your own computer or on a server; the first staff and member logins; starting again |
| 2 | [People and members: staff basics](02-people-and-members.md) | Staff | The staff shell, finding a person, the member page, membership statuses, applications, how people are added and changed today, duplicates |

Later pages (one issue each in the Documentation milestone; this draft is #179): to be chosen; candidates are groups and committees,
requirements and credentials, letters and certificates, saved lists and reports, the website and the directory,
roles and permissions, imports, and the API.

## Conventions

- **Bold** names a button, link, menu item or field exactly as it reads on the screen.
- `Code` is something you type: a command, an address or a value.
- A path such as **Members → Applications** is a menu in the staff sidebar, then an item in it.
- Every name, address and number in this guide and its screenshots is invented (demo data). Never take screenshots
  of an install with real member data.

## Screenshots to take

For the next pass. Unless a row says otherwise: a demo install made with `just demo` (200 members, seed 1, the
website on), logged in as `demo-staff@example.org`, browser window 1440 × 900, light theme, device scale factor 2,
PNG files in `docs/guide/images/` named by ID (for example `g1-01-mailpit-inbox.png`).

| ID | Page | Screen (address) | What to show | Notes |
|---|---|---|---|---|
| G1-01 | 1 | Terminal | The end of `just demo`: the counts, `OPEN_AMS_ASSOCIATION=...` and the two demo logins | Crop to the last lines |
| G1-02 | 1 | Login (`/accounts/login/`) | The login form with the **Send me a sign-in code** link highlighted | Logged out |
| G1-03 | 1 | Mailpit (`http://localhost:8025`) | The inbox with one sign-in code message open, the code visible | |
| G1-04 | 1 | Code entry (`/accounts/login/code/confirm/`) | The page asking for the emailed code | |
| G1-05 | 1 | Second factor set-up | The choice between an authenticator app and a passkey, on the first staff login | First staff login on a fresh demo |
| G1-06 | 1 | Staff home (`/admin/`) | The dashboard after the first login, sidebar expanded | |
| G1-07 | 1 | Portal home (`/portal/`) | The member portal as `demo-member@example.org` | Separate browser profile |
| G1-08 | 1 | Public website (`/`) | The demo website's home page | Website on |
| G2-01 | 2 | Staff home (`/admin/`) | The sidebar with the **Members** group open, items labelled | Annotate: People, Needs attention, Members, Documents, Reports |
| G2-02 | 2 | People (`/admin/people/`) | The people list, first page, all columns | |
| G2-03 | 2 | People, searched | A search by family name with a few results | Use a name from the demo data |
| G2-04 | 2 | People, filtered | The **Member number** filter open, **No member number** chosen | |
| G2-05 | 2 | Member page (`/admin/people/<id>/`) | Overview tab: header, member number, details, contact points, relationships, the memberships panel | A person with an active membership and a phone and address |
| G2-06 | 2 | Member page | The right-hand panels further down: groups, requirements, credentials, letters, directory | Scroll; may be two shots |
| G2-07 | 2 | Member page, History tab | A few change events, one expanded with old and new values | Make a change through the portal first |
| G2-08 | 2 | Membership status (`/admin/memberships/<id>/status/`) | The **Move to** form filled in (to Suspended, a reason, today, a note) | Before saving |
| G2-09 | 2 | Membership status | The list of moves after saving, with the success message | |
| G2-10 | 2 | Membership status | A move dated ahead, shown as scheduled with its **Cancel** button | |
| G2-11 | 2 | Applications (`/admin/memberships/applications/`) | The list of open applications | Demo data has some; else apply from the portal first |
| G2-12 | 2 | One application (`/admin/memberships/applications/<id>/`) | Answers, check results, checklist steps with **Mark done**, the **Approve** and **Reject** buttons | |
| G2-13 | 2 | Portal, apply (`/portal/memberships/apply/`) | The list of membership types a member can apply for | As the demo member |
| G2-14 | 2 | Portal, profile (`/portal/profile/`) | The member's own profile with the edit links for details and contact points | As the demo member |
| G2-15 | 2 | Portal, edit a phone | The phone form a member fills in | As the demo member |
| G2-16 | 2 | Terminal | `import_file` test run output: rows, columns, counts | Use the demo's `people.csv` from `demo_data --files` |
| G2-17 | 2 | Needs attention (`/admin/attention/`) | The queue filtered to **Possible duplicates** | |
