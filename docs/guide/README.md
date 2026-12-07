# How-to guide

Step-by-step instructions for people who run open-ams: setting it up and doing everyday staff work. The plan and
the reasons behind the design are elsewhere ([`../README.md`](../README.md)); this guide only says how to do things.

Written against `main` after the v0.3.2 staff essentials (first-run setup, adding and editing people, organizations
and memberships, portal invitations, imports and merges on screens). Where a screen differs in an older release, the
page says so.

## Pages

| # | Page | For | What it covers |
|---|---|---|---|
| 1 | [Set up a demo system](01-demo-setup.md) | Anyone trying open-ams | A demo install with invented data, on your own computer or on a server; the first staff and member logins; the second factor; starting again |
| 2 | [Set up a new install](02-first-run-setup.md) | Whoever installs it | The first-run setup screen or environment variables: the association and the first staff login; adding colleagues |
| 3 | [People and organizations](03-people-and-organizations.md) | Staff | Roles, the staff shell, finding a person, the member page, adding and editing people, contact points, organizations, portal invitations, notes and tasks, duplicates and merging, imports |
| 4 | [Memberships and applications](04-memberships-and-applications.md) | Staff | Adding memberships by hand, renewing and terms, status changes, deciding applications, staff-started applications, joining online |

Later pages (one issue each in the Documentation milestone): to be chosen; candidates are groups and committees,
requirements, credentials and evidence, letters and certificates, saved lists and reports, membership batches, the
website and the directory, roles and permissions, and the API.

## Conventions

- **Bold** names a button, link, menu item or field exactly as it reads on the screen.
- `Code` is something you type: a command, an address or a value.
- A path such as **Members → Applications** is a menu in the staff sidebar, then an item in it.
- Every name, address and number in this guide and its screenshots is invented (demo data). Never take screenshots
  of an install with real member data.

## Screenshots

In `images/`, named by page and order (`g3-02-member-page.png` is the second shot on page 3). Unless a page says
otherwise they come from a demo made with `just demo` (200 members, seed 1, the website on), logged in as
`demo-staff@example.org`, in a 1440 × 900 browser window, light theme, at device scale factor 2. Page 2's come from an
empty install. To retake one, use the same set-up so the names and numbers match the text; a few shots follow an
action on the page (an invitation sent, a status change scheduled, the sample import in `files/`), so take those
after doing it.
