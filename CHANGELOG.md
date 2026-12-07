# Release notes

Each release lists its changes, every migration (and any that are slow on large tables) and changed settings (D-0098).

## Unreleased

Seven migrations (`people.0006_personmerge_dropped`: see merging below; `people.0005_organization_website_this_association` and `setup.0001_initial`: see first-run setup; `accounts.0003_invitations` and `memberships.0007_application_drafts`: new tables, nothing slow; `people.0004_contact_point_uuids`: a UUID for every email address, phone and address; it
fills existing rows, so it takes a moment on large tables; `memberships.0006_term_note`: a note on each membership
term, empty for existing rows). One setting default changed.

- How-to guide (#180): four pages with screenshots in `docs/guide/`: a demo system, first-run setup, people and
  organizations, and memberships and applications, written for the v0.3.2 screens. Docs only.

- Screen-reader-only text on staff pages is hidden again: the v0.3.2 staff templates marked it with a class the
  staff shell does not have, so the Edit and Remove links on contact points and relationships printed the whole
  address or name and ran into the next panel; a long address in the first column now wraps instead (also the task list, person search, duplicates, merge search, group
  panels and the application checklist). They now use Wagtail's `w-sr-only`. No migration.

- Small findings of the second empty-install walkthrough (#213): an API write with a wrong code (contact type,
  group type, position, membership type) answers 422 naming the valid codes; the History tab names the API client
  that made a change, and names staff by their name; tasks and notes name staff by name, not email; the API
  clients page says clients can write; "Last signed in" no longer ends in two full stops; Active columns on the
  code-list screens read out "Yes" or "No" instead of "True" or "False". No migration.

- Sign-in and member page wording (#203, D-0211): signing in again within seconds of a confirmation code being sent
  says so, not "Too many failed login attempts"; the member page's directory panel says that a change takes effect
  when the directory is turned on, while it is off; the buttons on person and organization pages read **Add an email
  address**, **Add a phone** and **Add an address**. No migration.

- Organization people, task subjects and group search (#202, D-0210): **Add a person** on an organization's page
  (find the person, then role, start date and primary); the task list and task page name the person or organization a
  task is about; the staff search box finds groups by name. Adding a person to a group now finds them by full name.
  No migration.

- Merging two people no longer lists a contact point twice (#201, D-0209): an email address, phone or address the
  record kept already has is dropped, its "no calls", "no texts" and "no mail" marks carried over, and the compare
  screen says how many. Migration `people.0006_personmerge_dropped` (a new column on the merge records, nothing slow).

- Membership screens (#200, D-0208): a **Renew** action on a membership opens the term form with "Renewed" and the
  next term's dates filled in; saving a term that is already over, grace included, on an active or provisional
  membership first says that the daily job will lapse it and asks for a tick; **Start an application** says why it has
  no type to offer, and offers only "submit on their behalf" for a type that takes no online applications. No
  migration.

- Import mapping starts filled in (#199, D-0207): after an upload the columns whose names match a field are already
  mapped, and rows are matched on the first of UUID, member number or email that a mapped column holds; **Use** is
  for switching to a ready-made or saved mapping. No migration.

- First-run setup (#198, D-0206): a fresh install sets up its association (name, email, phone, website, postal
  address) and its first staff account (Executive role, person record, optional password) on a one-time screen at
  `/setup/`, opened by the link `migrate` prints while setup is unfinished (`django-admin setup_link` prints a new
  one); or from the environment: `OPEN_AMS_ASSOCIATION_NAME`, `_EMAIL`, `_PHONE`, `_WEBSITE`, `_ADDRESS_LINE1`,
  `_ADDRESS_LINE2`, `_ADDRESS_CITY`, `_ADDRESS_REGION`, `_ADDRESS_POSTAL_CODE`, `_ADDRESS_COUNTRY`,
  `OPEN_AMS_ADMIN_EMAIL`, `_GIVEN_NAME`, `_FAMILY_NAME` and `OPEN_AMS_SETUP_TOKEN` (new settings). Details set in
  the environment win and are locked for staff and API clients. The association is stored in the database;
  `OPEN_AMS_ASSOCIATION` still overrides it. An upgraded install with an association and a staff login with a role
  is marked set up at its next `migrate`; staff logins with a role that are not yet linked to the association become
  its employees then (primary only when they have no primary organization; #211). Organizations get a **website** (pages, API, reports). `demo_data` stores
  its association instead of printing an `OPEN_AMS_ASSOCIATION` line. Migrations: `people.0005_organization_website_this_association`
  (a new column with an empty default and a new table, nothing slow) and `setup.0001_initial` (new table).

- Staff notes, tasks and one search box (#187, D-0205): notes (pinned first, author and date; the author edits for 24
  hours) and tasks (assignee, due date, a link to a person or organization) on the member and organization pages;
  **Tasks** in the sidebar, a **My tasks** dashboard tile and overdue tasks in Needs attention; the sidebar search box
  finds people by name, email, phone or member number and organizations by name, and opens a single match directly.
  New module `open_ams.staffwork`; migration `staffwork.0001_initial` (new tables, nothing slow). No API.

- Group screens and API (#186, D-0204): **Groups** under Members lists groups by type and state; a group's page shows
  the roster on any date, other terms and subgroups. Add or edit a group, add a person by name or member number, give
  a position, correct, end or end a person's membership; the same from the member page. **Group types** and **Group
  positions** are under Settings. API: `/api/v1/groups/` and `/groups/{uuid}/members/` (read, add, change; a term's
  `id` identifies it). No migration; no new permission.

- Duplicate review and merge screens (#185, D-0203): **Duplicates** under Members lists the open pairs the rules
  found, oldest first. **Compare and merge** shows the two people side by side: choose the record to keep and, where
  both have a different value, whose value stays; see how many rows of each kind move; then merge, or mark the pair
  "not a duplicate". **Merge with…** on the member page finds the other person by name or member number. The
  "Possible duplicates" items in Needs attention link to the compare screen. No migration; no new permission
  (`people.merge_person`, `people.change_duplicatepair`).

- Import screens (#184, D-0202): **Imports** under Members in the staff sidebar. Upload a CSV or Excel file, choose
  what it holds (people, credentials, evidence, memberships), map its columns (start from the column names, a
  ready-made or a saved mapping; save a new one), run the test run, then the import as a background job with
  progress, and read the result row by row or download the report. The list is the history of past imports; the
  "Import errors" items in Needs attention link to the run. The screens show outcomes and messages by row number, not
  the file's cells; the report download holds them. No migration; no new permission.

- Staff admin branding (#156): navy and slate colours, our own mark, favicon and name in place of Wagtail's, in the
  light and dark themes. The staff shell now shows `OPEN_AMS_SITE_NAME`, whose default changed from `open-ams` to
  `Open AMS` (it also names the portal header and new authenticator app entries). Portal and website pages without a
  theme favicon show the same mark.

- Staff sidebar grouped (#158): **Members** (Applications, Batches, Saved lists), **Documents** (Batches, Bill run
  (mock)) and **Website** (Pages, Menus, Images, Files, Forms) are submenus; short labels and one icon per item.
  Wagtail's own Reports submenu is now **Activity**, so it no longer sits beside our Reports under the same name. The
  Website group shows only while the website is on: with it off, Images and Documents (now "Files") leave the
  sidebar too (their screens still answer; the theme setting's logo chooser can still upload an image). Who sees an
  item is unchanged; a group with nothing to show is left out.

- Reports and saved lists tidied (#159): each list and report screen has one action bar, with the main action
  first, the exports in an **Export** menu and the rarer actions (publish, copy, delete, the bulk actions) in a
  **More** menu (both menus need JavaScript, like Wagtail's own). A summary table has no empty first column: a
  subtotal names itself in the group column it closes. Column headings start with a capital on screen and in the
  PDF. The reports index uses the same column widths in every section. The report editor numbers only the steps it
  shows, keeps the fields panel in view with its own scroll and keeps each field's buttons on its line.

- Fixed (#120): a staff login with no member record no longer lands on "No member record" after setting up its
  second factor: every portal page sends it to the staff shell instead. Staff who do have a member record get a
  **Staff admin** link in the portal navigation. The demo install steps name the **Send me a sign-in code** link.

- Fixed (#155): the page explorer root (`/admin/pages/`) and the page type usage views answered 500. Wagtail's
  Sites screens (`wagtail.sites`) are now installed; **Settings → Sites** shows to those with rights on sites
  (superusers, unless a role is given them) and only while the website is on.

- Staff can add and edit people and organizations (#181, D-0199): **Add a person** and **Add an organization** on
  the people list, **Edit details** on the member page (details and custom fields, only the fields the user may
  change), add, edit and remove email addresses, phones and addresses (one preferred per kind), and add and end
  relationships. A new **Organizations** menu item lists organizations with an organization page (details, contact
  points, branches, current and past people, history). A person added who looks like someone already there is
  flagged for the Duplicates queue, never refused. The API can now write: `POST`/`PATCH` people and organizations,
  `POST`/`PATCH`/`DELETE` their contact points, for clients with write access to people; organizations can be read
  at `/api/v1/organizations/`. Contact points in API answers now carry a `uuid`.

- Staff can add memberships and terms by hand (#182, D-0200): **Add membership** on the memberships panel of the
  member page and, new, the organization page (type, association, starting status applied, provisional or active,
  join date, first term end), **Add term** on each admitted membership (joined, renewed, reinstated or entered by
  staff; dates from the type's term rule unless given) and **Edit** on each term to correct its dates while nothing
  links to it. A failed eligibility check is shown as warnings; a note says why staff go ahead and is kept on the
  term. A **membership importer** (person by member number, UUID or email; historic statuses and end dates kept as
  given; one term per row, granted "imported") with a ready-made "Simple membership file" mapping. The API can add
  them: `POST /api/v1/memberships/` and `POST /api/v1/memberships/{uuid}/terms/`, for clients with write access to
  memberships, and `GET /api/v1/memberships/{uuid}/terms/` reads the terms. A failed check answers 422 with the
  reasons under `eligibility`. Status still changes only through a status move.

- Portal invitations, online signup and staff-started applications (#183, D-0201): **Invite to the portal** on the
  member page and as a bulk action on saved lists (a link, valid 14 days, to set a password or sign in by emailed
  code; a resend replaces it); the member page shows whether a login exists and when it was last used, and lets
  staff disable or enable it (not a staff login). `/join/<type>/` lets a visitor apply online: name and email, a
  code from the email, then a login and the application form; a likely duplicate is flagged for staff. **Start an
  application** on the member page: staff pick a type, fill in what they know, and invite the person to finish it
  or submit it for them (recorded as submitted by staff). The API gains `POST /api/v1/people/{uuid}/invitation/`
  and `POST /api/v1/applications/`.

## 0.2.0 (2026-11-30)

The v0.3 milestone, website and directory (`docs/plan/12-roadmap.md`, tracker #106). Pre-1.0: not yet for real
member data. Upgrading from 0.1.x: the migrations below run on start; `deploy/compose/Caddyfile` changed (image
renditions at `/media/images/`) and `env.example` lists the new settings; an install that added its own routes to
the Caddyfile copies the new `/media/images/` handling into its own rather than replacing the file
(`deploy/compose/README.md`, "Upgrade"). The website stays off until `OPEN_AMS_WEBSITE` is set.

- Website module (#126, D-0185): `open_ams.website`, always installed, serves Wagtail pages at `/` when the new
  setting `OPEN_AMS_WEBSITE` is on. Off (the default), `/` redirects to `/portal/` (it answered 404 before), page
  addresses answer 404 and the page explorer, page reports, workflows and the dashboard's page panels are hidden in
  the staff shell. Members-only pages send visitors to the one login page; Wagtail's own front-end login only
  redirects there. Migrations: `website.0001_initial` (new, empty table) and `website.0002_home_page` (turns
  Wagtail's placeholder page into the home page, or adds one, and makes the default Site if there is none; fast).
- Website pages, blocks and menus (#127, D-0186): content, section and news pages (ten a page, Atom feed at
  `feed/`); blocks for rich text, images (alt text required), calls to action, YouTube and Vimeo videos, a public
  group's people and a published report without personal data (never run while the page waits). Main and footer
  menus as snippets, footer contact details as a setting. New permission actor "visitor" with the scopes
  `public_groups` and `public_group_terms`. New setting `WEBSITE_EMBED_FRAMES` (not from the environment); pages
  with a video allow those players' frames. Migrations: `core.0002_visitor_actor` (choices only),
  `website.0003_pages_menus_footer` (new tables), `website.0004_menus` (the two empty menus); Wagtail's
  `wagtailembeds` tables are new. All fast.
- Theme settings (#128, D-0187): **Settings → Theme** in the staff shell (executive role) sets a logo, favicon,
  colours and fonts for the portal and the website, served as `/theme/theme.css` and linked from every portal,
  login and website page. Colour pairs below WCAG 2.2 AA contrast are refused on save with the ratio shown. Fonts are
  system stacks or uploaded WOFF2/WOFF files served from `/theme/fonts/`. New setting `OPEN_AMS_TEMPLATES_DIR`: a
  directory of the association's own templates, searched first; the templates safe to override are listed in
  `docs/theming.md`. New permission `portal.change_themesettings`. Migration: `portal.0001_initial` (new table, fast).
- Search engines and page search (#129, D-0188): with the website on, `/sitemap.xml` (live pages with no
  restriction), `/robots.txt` (text from **Settings → Search engines**, the sitemap's address added) and `/search/`
  (PostgreSQL full text over the pages the visitor may see; a "Search" link in the header). Redirects (Wagtail's,
  under **Settings → Redirects**) with an import of CSV, TSV or XLSX files of old address and new address; moving a
  page or changing its slug leaves a redirect; redirects answer only while the website is on. Every page's head has a
  canonical address, Open Graph and Twitter card tags; pages get an "image for sharing" (Promote tab), else a news
  post's image, else the theme's logo. Absolute addresses use `OPEN_AMS_BASE_URL` when set, else the request's.
  New permissions for the executive role: `website.change_searchenginesettings` and Wagtail's redirect rights.
  Template `website/base.html` gains the block `page_meta`. Migration: `website.0005_share_image_search_engines`
  (a new nullable column on each page type's table and a new table; fast); Wagtail's `wagtailredirects` tables are
  new.
- Members-only pages and the website editor (#130, D-0189): **Settings → Members-only pages** limits a page and those
  below it to current members holding chosen membership types or serving in chosen groups (any current member when
  none is chosen). Visitors not signed in go to the login page and back; signed-in people without access get a page
  saying why, with links to the portal and to applying. Members-only pages are left out of the sitemap, page
  listings and others' search results, and every restricted page is answered `Cache-Control: private`. New starter
  role "Website editor" (pages, images, documents, menus and website settings; no member data); the executive role
  gets the same page and media rights. New permissions `website.*_membersonly`. Migration:
  `website.0006_members_only` (new tables and history triggers; fast).
- Website forms (#131, D-0190): a "form page" type built with Wagtail's form builder. Submissions are listed and
  exported under **Forms** in the staff shell by holders of the new permission `website.view_form_submissions`
  (executive role; the website editor does not get it); each form's "email staff at" addresses get a
  `website.form_submitted` message with a link, and each submission is an item in "Needs attention" until done.
  Spam checks: a honeypot field, a minimum fill time and a per-address rate limit; caught posts are counted in the
  metric `open_ams_website_form_spam_total`, not stored. New settings `OPEN_AMS_WEBSITE_FORM_RATE_LIMIT` (10 an
  hour), `OPEN_AMS_WEBSITE_FORM_MIN_SECONDS` (3) and `OPEN_AMS_RETENTION_FORM_SUBMISSIONS_DAYS` (365, a new form's
  retention; the nightly job prunes each form's older submissions). New templates `website/form_page.html` and
  `website/form_page_landing.html`, safe to override. Migration: `website.0007_formpage_formfield` (new tables,
  fast); Wagtail's `wagtailforms` table is new.
- Media storage and page caching (#132, D-0192): uploaded files may live in a private S3-compatible bucket instead
  of the `media` volume: new settings `OPEN_AMS_S3_BUCKET`, `OPEN_AMS_S3_ENDPOINT_URL`, `OPEN_AMS_S3_REGION`,
  `OPEN_AMS_S3_PREFIX` and `OPEN_AMS_S3_ADDRESSING_STYLE`, keys from `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY`
  (new dependency django-storages with boto3). File addresses stay on the install; image renditions are answered at
  `/media/images/` by Caddy from the volume or else by the app (the Caddyfile changed: re-download it on upgrade).
  With a bucket the nightly backup holds the database only; see the install guide for the bucket's own backup.
  Public pages for visitors without a session are kept in a page cache, emptied on every change pages show, and sent
  with `Cache-Control: public, max-age=60` and `Vary: Cookie`; every other page says `private`. New settings
  `OPEN_AMS_WEBSITE_PAGE_CACHE_SECONDS` (600; 0 off) and `OPEN_AMS_WEBSITE_MAX_AGE` (60). A CDN in front is
  documented. Fixed: documents linked from pages are served at `/documents/` (Wagtail's document URLs were not
  mounted, so such a page failed to render). Migration: `website.0008_page_cache_table` (a new cache table, fast).
- Member directory (#133, D-0193): new module `open_ams.directory`, off until staff turn it on under **Settings →
  Member directory** (executive role; new permission `directory.change_directorysettings`). Lists people whose current
  membership type gives the benefit "Listed in the member directory", with the fields staff choose; members with a
  current membership search it in the portal (`/portal/directory/`) and leave or rejoin it from their profile; staff
  opt a person out on the member page. Fields marked public appear on the new website page type "member directory"
  and in a snippet at `/directory/embed/` that only the sites named in the setting may frame. API clients with the new
  resource `directory` read it at `/api/v1/directory/`. New permission actor "directory", catalogue field
  `people.directory_opt_out`, layer hook `register_directory_search`, portal hook `register_profile_section`; new
  template `website/directory_page.html` safe to override. Migrations: `core.0003_directory_actor` (choices only),
  `directory.0001_initial` (new tables), `website.0009_directory_page` (new table). All fast.
- Website accessibility guards (#134, D-0194): an image block or a news post's image needs its alt text unless the
  editor marks it decorative (then it gets an empty `alt`). The page editor checks the headings editors add below the
  title (rich text and block headings): one that skips a level or is empty is a warning when a draft is saved and
  stops publishing. Editors see Wagtail's user bar, with its accessibility checker, on public pages
  (`website/base.html` now ends with `{% wagtailuserbar %}`). Every website page type, the thank-you page after a form
  and the editor's user bar are checked with axe in the browser tests. Migration: `website.0010_image_decorative`
  (a new column with a default, and block definitions only; fast).
  `ACCESSIBILITY.md`: the WCAG 2.2 AA target, what is checked, known limitations and how to report a barrier.
- Demo site (#135, D-0137): `demo_data` now also sets a theme (green colours, an invented round logo that is also the
  favicon, fonts already on people's devices), a "Join us" page with section headings and a link to the portal's
  applications, and invented pictures (a decorative one on the home page, one with alt text and a caption on the
  history page, three on news posts, the newest also the home page's image for sharing). Every demo page passes the
  heading check. `just dev` and `just demo` now turn the website on (`OPEN_AMS_WEBSITE=1`), and the Compose demo
  install steps set it. No new settings or migrations.
- Load test with public pages (#136, D-0195): `tools/load-test.sh` turns the website on and adds 4,000 website
  visits an hour (`LOAD_SITE_VISITS_PER_HOUR`; cached and built pages, search, the directory, the contact form) and
  the members-only page and portal directory to member visits. Users now visit at a steady rate (Locust's
  `constant_pacing` kept them in step), the test waits for the demo's background jobs and names the demo
  association. Results in `docs/load-test.md`: 95% of all requests under 200 ms, at most 1.14 GB; the minimum
  server stays 2 CPUs, 4 GB.

## 0.1.1 (2026-11-29)

A bug-fix release, found on the first test server (#109).

- Staff could not issue a letter or certificate from a member's page: the Issue buttons got a 403 (CSRF token
  missing), because the member page left the token out of the panels it includes. Fixed, with a test that enforces
  CSRF checks. Migrations: none. Settings: no changes.

## 0.1.0 (2026-11-28)

The first release, made when the repository went public (D-0180). It holds the v0.1 and v0.2 milestones
(`docs/plan/12-roadmap.md`). Pre-1.0: not yet for real member data, and there is no money handling yet.

- Project scaffold: `open_ams` and `open_ams_realtor` packages on Python 3.14 and Django 6.0, settings from the
  environment (`DATABASE_URL`, `SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS`, `OPEN_AMS_LAYERS`, `LANGUAGE_CODE`,
  `STATIC_ROOT`), local PostgreSQL 18, and the `tools/check.sh` gate (#11). Migrations: none of our own.
- CI on GitHub Actions: `tools/check.sh` on PostgreSQL 18, a DCO sign-off check on pull requests
  (`tools/dco-check.sh`), pip-audit on the locked packages, a gitleaks secret scan; weekly Dependabot updates for
  Python packages and Actions (#12). Migrations: none.
- Background jobs (#13, D-0019, D-0108, D-0128): `open_ams.jobs` on Procrastinate 3 (`@task`, `@schedule`, failed and
  stuck job lists), the `manage.py worker` process, and a nightly pruning job that keeps finished jobs 30 days and
  failed jobs a year. New settings: `OPEN_AMS_TIME_ZONE`, `OPEN_AMS_RETENTION_FINISHED_JOBS_DAYS`,
  `OPEN_AMS_RETENTION_FAILED_JOBS_DAYS`. Migrations: Procrastinate's own (its tables, types and functions; new and
  empty, so fast).
- Change history (#14, D-0021, D-0100, D-0108, D-0130): `open_ams.history` on django-pghistory 3 (`@track`,
  `context`, `events_for`), with the user and path of each request on its changes; staff accounts and their group and
  permission links tracked (no password hashes); Wagtail 7.4 installed for its audit log of admin actions
  (`log_action`); login, logout and failed-login records and access records (`record_access`), pruned after a year.
  New setting: `OPEN_AMS_RETENTION_ACCESS_RECORDS_DAYS`. Migrations: `history.0001_initial` (new tables and
  triggers on `auth_user` and its link tables), plus Wagtail's, taggit's and pghistory's own; all on new or small
  tables, so fast.
- Reporting catalogue base (#15, D-0070, D-0101, D-0131): `open_ams.reporting` with sources, fields (stable keys,
  former keys, types, computed fields, permission, sensitive and personal flags) and relations, declared in each app's
  `catalogue.py`; `resolve()` for field paths across relations; a system check (`reporting.E001`) and a generated
  test per field. No sources yet (they come with the modules). Migrations: none.
- Permission service (#16, D-0025, D-0101, D-0106, D-0132): `open_ams.permissions` with action permissions on
  Django groups as roles, five starter roles (executive, membership, accounting, education, read-only) installed by
  `migrate`, the field policy on catalogue fields (see, edit, sync-only per actor; sensitive fields off until switched
  on, then behind `permissions.view_sensitive`) and record scopes as query filters, declared in each app's
  `access.py`; a system check (`permissions.E001`). Groups and their permissions now appear in the change history.
  `django.contrib.postgres` is installed. Migrations: `permissions.0001_initial` (new tables, triggers on the new
  role table) and `history.0002_tracked_groups` (triggers on `auth_group` and its permission links); small tables,
  so fast.
- People (#17, D-0021, D-0026, D-0027, D-0033, D-0133): `open_ams.people` with persons (full names without length
  limits, optional unique member number, UUID, an optional login account, birth date as a sensitive field),
  organizations (kind, parent), relationships (role, dates, one current primary) and email addresses, phones and
  addresses owned by a person or an organization (exactly one, one preferred per owner and type, opt-out flags).
  Code lists for relationship roles and contact types, with starter entries in the association's language. The
  platform app `open_ams.core`: the code-list base, custom fields (a `custom` JSON field with a GIN index, field
  definitions, validation in `full_clean()`, access through the permission service) and the stored switch that turns
  a sensitive field on (`SensitiveField`). Catalogue sources `people`, `organizations`, `relationships`,
  `email_addresses`, `phones`, `addresses`; field rules for the member; the member's own-record scopes; grants to the
  starter roles. `PermissionService.rule_access` applies a field rule outside the catalogue. Migrations:
  `core.0001_initial`, `people.0001_initial` (new tables, indexes and history triggers) and
  `people.0002_starter_code_lists` (a few rows); all new tables, so fast.
- Groups and federation (#18, D-0028, D-0029, D-0134): `open_ams.groups` with groups (type, parent, dates,
  visibility, custom fields) and terms (a person in a position in a group, with dates; no overlapping terms for the same
  position, enforced by an exclusion constraint), code lists for group types and positions with starter entries,
  `current()` for groups and terms in force on a day. Catalogue sources `groups` and `group_memberships` and a
  `group_memberships` relation on `people`; member scopes (visible groups, own terms); grants to the starter roles.
  Federation: an association's parent must be an association; `this_association()` and `federation()`. New setting:
  `OPEN_AMS_ASSOCIATION`. Migrations: `groups.0001_initial` (creates the `btree_gist` extension, new tables, indexes,
  the exclusion constraint and history triggers) and `groups.0002_starter_code_lists` (a few rows); all new tables, so
  fast. `people` has no new migration (the association rule is in `full_clean()`).
- Duplicates and merge (#19, D-0030, D-0135): matching rules (similar names by trigram, the same email, the same
  phone) flag likely duplicate people every night and for one person on request; staff dismiss a pair or merge it
  (`merge_people`, permission `people.merge_person`): the survivor keeps its values unless staff take others, every
  row pointing to the merged person moves, the merged UUID redirects (`resolve_person`), both histories read together
  (`history_of`), and `person_merging` / `person_merged` signals let other modules refuse or react. Catalogue sources
  `duplicate_pairs` and `person_merges`; grants to the starter roles. `open_ams.history.events_for` takes
  `former_pks`. New settings: `OPEN_AMS_DUPLICATE_RULES`, `OPEN_AMS_DUPLICATE_NAME_SIMILARITY`. Migration:
  `people.0003_duplicates_and_merges` (creates the `pg_trgm` extension, two new tables and a trigram index on the
  names of people; the index is built in one step, which is fast at v0.1 sizes).
- Import framework (#20, D-0032, D-0136): `open_ams.imports` reads CSV (UTF-8) and Excel (`.xlsx`) files, maps their
  columns to fields (suggested from the column names, saved by name, or ready-made from a module or layer), runs a
  test run that rolls everything back, then the import as a background job (chunked, resumable, one bad row does not
  stop the rest), and writes a CSV report of every row. The people importer matches on UUID (merged UUIDs too),
  member number, email or a text custom field, never clears a value, adds email addresses, phones and addresses, and
  flags possible duplicates. `manage.py import_file` runs it from the command line. Catalogue source `import_runs`;
  grants to the starter roles; import rows pruned nightly. New setting: `OPEN_AMS_RETENTION_IMPORT_ROWS_DAYS`. New
  dependencies: openpyxl, defusedxml. Migration: `imports.0001_initial` (three new tables and history triggers on
  saved mappings; fast).
- Demo data generator (#21, D-0103, D-0113, D-0137): `manage.py demo_data --members N --seed S [--files DIR]` fills
  an empty database with an invented association: the federation, firms and branch offices, members and other
  people with contact points, relationships and a custom field, people entered twice (flagged; one pair merged, one
  dismissed), a board, committees, chapters, interest groups and a dissolved task force, and a `demo-staff` user in
  the executive role. `--files` writes an example `people.csv` for `import_file`. The platform app `open_ams.demo`
  runs one step per module from each app's `demo.py`. No new settings or dependencies. Migrations: none.
- Staff-shell prototype (#22, D-0120, D-0138): the Wagtail admin at `/admin/` is the staff shell. It has a member
  list (sortable columns, live search by name, member number or email, a member-number filter), a member page
  (summary, contacts, relationships, custom fields, group terms, history; it writes an access record) and a mocked
  bill run for superusers (new app `open_ams.billing`; nothing is billed). Modules add panels to the member page
  with `open_ams.people.staff.register_member_panel`. The starter roles get `wagtailadmin.access_admin`. Installs
  Wagtail's users, documents, images and search apps. htmx 2.0.11 is vendored. New setting: `OPEN_AMS_BASE_URL`.
  Migrations: Wagtail's own for the added apps (new tables, fast).
- Notifications, minimal (#23, D-0062, D-0139): `open_ams.notifications` stores every message as a record (kind,
  topic, recipient, template, merge data as JSON, rendered subject and bodies, batch, status) and hands it to the
  direct backend from a background job, once per record. Modules register message kinds in their `notifications.py`
  and send with `notifications.send(kind, to=..., data=...)`; default templates ship in
  `templates/notifications/<kind>/` and a system check (`notifications.E001`) finds missing ones. Secret kinds (login
  codes) keep no merge data or body after sending. `manage.py send_test_message ADDRESS [--now]` checks an install's
  email setup. Catalogue source `messages` (bodies need the new `notifications.view_message_body` permission, granted
  to the executive and membership roles); message bodies pruned nightly after two years. New settings:
  `OPEN_AMS_FROM_EMAIL` (`check --deploy` warns when unset), `EMAIL_BACKEND` (`smtp`, `console`, an anymail
  provider name or a dotted path), `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`,
  `EMAIL_USE_TLS`, `EMAIL_USE_SSL`, `EMAIL_TIMEOUT`, `ANYMAIL_*`, `OPEN_AMS_RETENTION_MESSAGE_BODIES_DAYS`; they fill
  Django 6.1's `MAILERS` setting, so Django 6.1 is now the minimum. New dependency: django-anymail. Migration:
  `notifications.0001_initial` (two new tables; fast).
- User model (#24, D-0031, D-0140): `open_ams.accounts` with `accounts.User`, logging in by email address (no
  username), tracked in the change history with its role and permission links. `import_file --user` takes an email
  address; the demo staff user is `demo-staff@example.org`. Migrations: `accounts.0001_initial` (new); the history
  migrations are regenerated as `history.0001_initial` (development databases must be recreated; nothing was
  released).
- Logins (#24, D-0078, D-0100, D-0141): django-allauth 65 with MFA (new dependency `django-allauth[mfa]`) at
  `/accounts/`: password, emailed code, passkeys and TOTP; staff must add TOTP or a passkey; no self-signup; passwords
  of 12 characters or more checked against breached passwords (Have I Been Pwned, falling back to the common-password
  list); lockout after repeated failures; staff sessions of 8 hours with 30 minutes idle, member sessions of 14 days.
  Login codes, resets and security notices are sent as notification kinds. `/admin/login/` sends to the new login.
  New settings: `OPEN_AMS_SITE_NAME`, `OPEN_AMS_PASSWORD_BREACH_CHECK`, `OPEN_AMS_LOGIN_FAILURES`,
  `OPEN_AMS_LOCKOUT_MINUTES`, `OPEN_AMS_STAFF_SESSION_HOURS`, `OPEN_AMS_STAFF_IDLE_MINUTES`,
  `OPEN_AMS_MEMBER_SESSION_DAYS`. Migrations: allauth's own (new tables), `accounts.0002_cache_table` (the
  `open_ams_cache` table); all new, so fast.
- Member portal shell (#25, D-0075, D-0106, D-0142): `open_ams.portal` at `/portal/`, mobile first, with a home page
  and a profile page that shows and edits the member's own record only through the field policy (details, custom
  fields, email addresses, phones, addresses) and links to login email, password and two-step settings. Modules add
  pages with `open_ams.portal.register_page`. allauth's login pages take the portal look; members land on `/portal/`
  after login. `OPEN_AMS_SITE_NAME` now also names the portal. The demo adds a member login,
  `demo-member@example.org` (sign in with an emailed code). Portal and login pages are checked with axe-core in
  Playwright tests (new dev dependencies `playwright`, `axe-playwright-python`; CI installs Chromium). Migrations:
  none.
- Security headers (#26, D-0100, D-0102, D-0143): a Content Security Policy on every page (no inline code; the Wagtail
  admin allows inline scripts and styles), HSTS on HTTPS requests (one year by default), same-origin framing and
  referrer policies, `nosniff`; Gravatar and Wagtail's upgrade check turned off; `SECURITY.md` with private
  reporting. New settings: `OPEN_AMS_HSTS_SECONDS`, `OPEN_AMS_HSTS_INCLUDE_SUBDOMAINS`, `OPEN_AMS_HSTS_PRELOAD`,
  `OPEN_AMS_TRUST_FORWARDED_PROTO`, `OPEN_AMS_SSL_REDIRECT`. Browser tests fail on any CSP violation. Migrations:
  none.
- Monitoring (#27, D-0099, D-0144): `open_ams.observability` with JSON log lines on standard error (request ID, user
  ID and route; exceptions by type only, no paths, no job arguments), an `X-Request-ID` on every response, one access
  line per request; `/healthz` and `/readyz` for container checks; Prometheus `/metrics` behind a bearer token
  (request counts and latency by route, job queue depth, stuck jobs, waiting and failed messages); optional
  Sentry-compatible error reports with an allow-list scrubber. New dependencies `prometheus-client`, `sentry-sdk`.
  New settings: `OPEN_AMS_LOG_FORMAT`, `OPEN_AMS_LOG_LEVEL`, `OPEN_AMS_METRICS_TOKEN`, `PROMETHEUS_MULTIPROC_DIR`,
  `OPEN_AMS_SENTRY_DSN`, `OPEN_AMS_SENTRY_ENVIRONMENT`. Migrations: none.
- Container image and Compose deployment (#28, D-0023, D-0094, D-0145): a `Dockerfile` (one image for web, worker
  and migrations; Python 3.14 slim, non-root, static files collected with hashed names and served by WhiteNoise),
  gunicorn settings in `open_ams.gunicorn_conf` (shared metrics across web processes), and `deploy/compose/` with
  `db`, `migrate`, `web`, `worker` and `caddy` plus an install guide; `tools/compose-smoke.sh` and a CI job that
  builds the image and checks the Compose setup. New settings: `MEDIA_ROOT`, `WEB_CONCURRENCY`, `OPEN_AMS_WEB_PORT`,
  `OPEN_AMS_WEB_TIMEOUT`; `STATIC_ROOT` now also turns on hashed static file names. New dependencies: gunicorn,
  WhiteNoise. The development database's Compose project is now `open-ams-dev` (same volume). Migrations: none.
- Backups and restore for one server (#29, D-0097, D-0146): a `backup` Compose service (its own image in
  `deploy/compose/backup/`: PostgreSQL 18 client, age, rclone) makes a nightly age-encrypted backup of the database
  and media files to S3-compatible storage or any rclone remote, keeping 30 daily and 12 monthly copies; the
  `restore` service restores one into a scratch database to check it (`--test`, row counts of every table and media
  files compared) or over the live install (`--live --yes`). New app module `open_ams.backups`: run records, the
  `open_ams_backup_last_success_timestamp_seconds` and `open_ams_backup_missed` gauges and a morning check. New
  settings: `OPEN_AMS_BACKUP_CHECK` (app); `OPEN_AMS_BACKUP_*` and `RCLONE_CONFIG_*` in the new `backup.env`
  (Compose). `COMPOSE_PROFILES` in `env.example` gains `backup`. Migrations: `backups.0001_initial` (a new table,
  fast).
- Release images (#30, D-0103, D-0147): `.github/workflows/release.yml` builds the app image and the backup image,
  scans them with Trivy (fails on a fixable HIGH or CRITICAL vulnerability), publishes them to GHCR
  (`ghcr.io/jeremeybingham/open-ams` and `open-ams-backup`) with an SPDX SBOM, and signs them with cosign (keyless,
  with the SBOM as a signed attestation, once the repository is public). The images drop the base image's unused pip
  and gosu and take Debian's security updates at build. Compose pulls the backup image instead of building it: new
  setting `OPEN_AMS_BACKUP_IMAGE` in `env.example` (the same release tag as `OPEN_AMS_IMAGE`). Migrations: none.
- Client addresses behind a proxy (#31, D-0148): new setting `OPEN_AMS_TRUSTED_PROXY_COUNT` (Compose sets 1), so
  the login rate limits and login records see the member's address, not Caddy's. Migrations: none.
- Load test (#31, D-0149): `tools/load-test.sh` runs the Compose install on a box the size of the minimum server and
  Locust against it (`loadtest/`): portal logins and staff pages at the D-0104 peak, memory at rest and under load.
  Migrations: none.
- Password hashes (#31, D-0150): Argon2id instead of PBKDF2, which took 630 ms a login on the minimum server.
  Existing passwords still work and are rehashed at the next login. New dependency: argon2-cffi. Migrations: none.
- Load test results (#31, D-0151): `docs/load-test.md`. The minimum server stays 2 CPUs, 4 GB and 40 GB, now
  measured: 95% of requests under 300 ms at the peak hour, at most 884 MB of memory. Migrations: none.
- Memberships (#68, D-0034, D-0035, D-0037, D-0152 to D-0156): `open_ams.memberships` with membership types as data
  (holder kind, calendar or anniversary terms, grace period, benefit flags, eligibility checks: minimum and maximum
  age, holds another type), memberships held by a person or organization with this or another association, and terms
  as child rows that never overlap; a registry for layers' checks, benefits, types and validators; a memberships
  panel on the staff member page (renewal due marked) and type screens under Settings; catalogue sources
  `membership_types`, `memberships`, `membership_terms` (dates marked `dated` for as-of reports) and relations from
  people and organizations; field rules, member scopes and starter-role permissions; demo memberships. Persons and
  organizations holding a membership can no longer be deleted. Migrations: `memberships.0001_initial` (new tables,
  history triggers, an exclusion constraint; new and empty, so fast).
- Membership lifecycle (#69, D-0036, D-0041, D-0157 to D-0162): every status move goes through
  `open_ams.memberships.lifecycle.move`, checked against a table of allowed moves and written as a status change row
  (from, to, reason, note, who, effective date, source); moves dated ahead are applied by a daily job
  (`open_ams.memberships.apply_status_moves`, 00:05), which also lapses memberships whose grace period is over.
  Suspensions and terminations need a staff member's own move or a confirmed membership batch: jobs, imports and
  layers prepare batches, staff review and confirm them. Each applied move sends `signals.status_changed`; layers
  map their status codes onto the core states with `registry.register_status_codes`. Staff screens: a status page
  per membership (move, cancel a scheduled move) and membership batches (list, prepare, review, confirm, cancel);
  status labels (renamable) and status change reasons (a code list) under Settings. New permissions
  `memberships.move_membership` and `memberships.confirm_membershipbatch` (executive and membership roles); catalogue
  sources `membership_status_changes` and `membership_batches`; demo moves and a batch. Migrations:
  `memberships.0002_lifecycle` (new tables, history triggers, an index; new and empty, so fast) and
  `memberships.0003_starter_lifecycle_lists` (status labels and starter reasons).
- Needs-attention work queue (#70, D-0069, D-0163): `open_ams.attention`, one staff screen (menu item "Needs
  attention") listing what waits for a person, filtered by kind, assignee and age, with assign, snooze and done; open
  counts on the admin dashboard and the gauge `open_ams_attention_items{kind}`. First sources: membership batches
  waiting for review, possible duplicates, import errors, failed message deliveries, failed and stuck background
  jobs. New permission `attention.view_job_problems` (executive role). Migrations: `attention.0001_initial` (a new
  table with its change-history triggers; fast).
- Membership applications without payment (#71, D-0038, D-0164): a type may take online applications (a new setting
  on the type, with its questions and checklist steps); the portal page "Apply" lists the open types and the member's
  own applications with their steps, and a form per type takes the member's details, the membership's custom fields
  and the answers. Staff decide on the "Membership applications" screen: checks (the type's eligibility checks and
  any a layer registers with `register_application_check`) run on submission and before approval and never reject on
  their own; approval moves to provisional while steps are open, else active, and grants the first term; ticking the
  last step makes a provisional membership active. Waiting applications appear in "Needs attention". Messages
  `memberships.application_received`, `_approved`, `_rejected`. New permission `memberships.decide_application`
  (executive and membership roles); catalogue sources `membership_applications` and `membership_application_steps`;
  record scopes `own_applications` and `own_application_steps`; a "Checklist steps" code list under Settings. Migrations:
  `memberships.0004_applications` (a column with a database default on membership types, new tables and history
  triggers; fast) and `memberships.0005_starter_checklist_steps` (three starter steps).
- Credentials (#72, D-0042, D-0165): a new core module `open_ams.requirements` with credential records (person, type,
  issuer, number, region, issue and expiry dates, status, source, last check), a "Credential types" code list under
  Settings (starter types license, designation, certification), a Credentials panel on the member page with add,
  change, remove and check screens, the eligibility check "holds a credential type", an adapter registry for checks
  with outside issuers (`register_adapter`; none in the core), the `credentials` importer, demo credentials and
  catalogue sources `credential_types` and `credentials` (with relations from people and issuing organizations).
  Permissions `requirements.*_credential` and `*_credentialtype` for the starter roles; record scope
  `own_credentials`. Migrations: `requirements.0001_initial` (new tables and history triggers; fast) and
  `requirements.0002_starter_credential_types` (three starter types).
- Evidence (#73, D-0040, D-0166): evidence records in `open_ams.requirements` (person, kind, title, provider,
  hours, completion date, source, status, who entered it, an optional file, a link to what made it); an "Evidence
  kinds" code list under Settings (starter kinds course, continuing education, other); an Evidence panel on the member
  page with add, change, approve or reject and remove screens and a file download; "My learning" in the portal, where
  a member sends evidence with a file (pending until staff approve it); pending submissions in "Needs attention";
  messages `requirements.evidence_received`, `_approved`, `_rejected`; the `evidence` importer, linked to its run
  through the new `open_ams.imports.current_run()`; demo evidence; catalogue sources `evidence_kinds` and `evidence`
  (with a relation from people). New permission `requirements.decide_evidence` and `requirements.*_evidence`,
  `*_evidencekind` for the starter roles; record scope `own_evidence`. New setting `OPEN_AMS_EVIDENCE_MAX_MB`
  (default 10). Migrations: `requirements.0003_evidence` (new tables and history triggers; fast) and
  `requirements.0004_starter_evidence_kinds` (three starter kinds).
- Requirement engine (#74, D-0039, D-0167): requirement rules in `open_ams.requirements` under Settings, with four
  core rule types (credit hours, a named course, a valid credential, a document on file; layers add more with
  `register_rule_type`), fixed or rolling cycles, a new-member window, membership types it applies to and types
  exempt from it; person exemptions with reason, dates and who granted them; a stored status per person, rule and
  cycle (met, due, overdue, exempt), recalculated on every change to a person's evidence, credentials, memberships or
  exemptions, by the job `open_ams.requirements.recalculate_rule` when a rule changes and nightly at 00:30
  (`open_ams.requirements.recalculate_all`); a Requirements panel on the member page with exemption screens; "My
  requirements" in the portal; overdue requirements in "Needs attention"; the gauge `open_ams_requirement_statuses`;
  demo rules, exemptions and statuses; catalogue sources `requirement_rules`, `requirement_statuses` and
  `requirement_exemptions` (with relations from people). Permissions `requirements.*_requirementrule`,
  `*_requirementexemption` and `view_requirementstatus` for the starter roles; record scope
  `own_requirement_statuses`. Migration: `requirements.0005_requirement_rules` (new tables and history triggers;
  fast).
- Reminders and sanction batches (#75, D-0041, D-0168): reminder days before and after the deadline on each
  requirement rule (default 90/60/30 and 1/30) and before and after expiry on each credential type (default
  90/60/30), sent by the nightly job through notifications (kinds `requirements.reminder` and
  `requirements.credential_reminder`) and recorded once each; suspend and terminate days on the rule, on which the
  job prepares a membership batch for staff to confirm; people who meet the requirement are taken out of a waiting
  batch; "Needs attention" suggests reinstatement (`reinstatement_suggested`); demo orientation rule, reminders and
  sanctions; catalogue sources `requirement_reminders` and `requirement_sanctions` (relations from people and rules,
  new fields `suspend_after_days`, `terminate_after_days`). Permissions `requirements.view_reminder` and
  `view_sanction` for the roles that view statuses. Migration: `requirements.0006_consequences` (new columns with
  defaults on rule and credential type tables, two new tables, history triggers recreated; fast).
- Letters and certificates (#76, D-0043, D-0169): new module `open_ams.documents` with registries of document kinds
  and good-standing checks; letters of good standing, membership certificates and requirement completion
  certificates as PDFs (WeasyPrint, pypdf) with a check code; "My documents" in the portal; issue and withdraw from
  the member page; document batches by membership type run by a job with one combined PDF; the public check page at
  `/check/`; demo letters, a certificate and a batch; catalogue sources `documents` and `document_batches`.
  Permissions `documents.*_document`, `withdraw_document` and `*_documentbatch` for the starter roles; record scope
  `own_documents`. New setting `OPEN_AMS_PAPER_SIZE`. The image now installs Pango, HarfBuzz and DejaVu fonts.
  Migration: `documents.0001_initial` (new tables and history triggers; fast); `memberships.0001_initial` gains a
  dependency on `groups.0001_initial` (no schema change).
- Saved lists and bulk actions (#77, D-0071, D-0170): the filter language `open_ams.reporting.filters` (versioned
  JSON, conditions on catalogue fields and relations, all/any groups, relative dates with `register_relative_date`;
  memberships adds "this membership year", requirements "the current cycle"); new module `open_ams.lists` with
  dynamic and static lists, sharing (private, roles, all staff), folders, the "Saved lists" staff screens with an
  editor that works without JavaScript, CSV and Excel exports (each recorded as an access record), tags on people, and
  bulk actions behind a review-and-confirm step (add to a group, add or remove a tag, prepare a membership batch;
  `register_action`); demo lists, tags and a bulk action run; catalogue source `person_tags` and the people relation
  `tags`. Permissions `lists.*_savedlist`, `export_savedlist`, `*_tag` and `*_persontag` for the starter roles.
  Migration: `lists.0001_initial` (new tables and history triggers; fast).
- Report builder (#78, D-0171): new module `open_ams.reports` with versioned report definitions (list and summary
  reports: filter or saved list, columns across relations, groupings, summaries, subtotals and totals, sort, limit,
  parameters, as-of dates), the "Reports" staff screens with a one-page editor, field tree and live preview (htmx),
  drill-down to the rows behind a number, background runs with a `reports.ready` message, CSV, Excel and PDF exports
  (each an access record), sharing, folders, favourites and copies, a run log and an upgrade check on `migrate` and
  `manage.py check_reports` (shown in "Needs attention"); a condition in the filter language can take a parameter;
  demo reports. Permissions `reports.*_report` and `export_report` for the starter roles. New settings:
  `OPEN_AMS_REPORT_TIMEOUT`, `OPEN_AMS_REPORT_INLINE_ROWS`, `OPEN_AMS_REPORT_JOB_TIMEOUT`, `OPEN_AMS_REPORT_MAX_ROWS`,
  `OPEN_AMS_REPORT_KEEP_DAYS`. Migration: `reports.0001_initial` (new tables and history triggers; fast).
- First API endpoints and API client tokens (#79, D-0172): `/api/v1/` on Django Ninja with its OpenAPI document at
  `/api/v1/openapi.json`; read people (with contacts) and memberships by UUID or in pages, through the client's
  field policy and record scopes (new scopes `current_members`, `current_memberships`); tokens shown once and
  stored hashed, access per resource, optional expiry, revoking, a per-client rate limit (429) and a log of every
  call by route, pruned after a year; staff screens under Settings, "API clients"; a demo client. Permissions
  `api.*_apiclient` for the executive role. New settings: `OPEN_AMS_API_RATE_LIMIT`,
  `OPEN_AMS_RETENTION_API_CALLS_DAYS`. Migration: `api.0001_initial` (new tables and history triggers; fast).
- JSON output and published reports (#80, D-0173): JSON and NDJSON exports of reports, runs and saved lists in a
  versioned layout (`open-ams.report` version 1, rows keyed by catalogue field key); a report or saved list can be
  published at `/api/v1/reports/<key>/` (`latest.<fmt>` with json, ndjson, csv, xlsx and pdf, `POST run`, `runs/`),
  with a maximum age, background runs, one shared run per parameters, ETags and `Cache-Control`; runs with its
  publisher's permissions and stops (shown in "Needs attention") when they no longer hold; API clients get access to
  named published reports; secret URLs for reports without personal fields; signed webhook pushes with retries and
  failed deliveries in "Needs attention"; staff screens under Reports, "Published reports"; demo publication and
  webhook. Permission `reports.publish_report` for the executive role. New settings:
  `OPEN_AMS_REPORT_PUBLISHED_KEEP_RUNS`, `OPEN_AMS_REPORT_PUBLISHED_KEEP_DAYS`, `OPEN_AMS_REPORT_WEBHOOK_BODY_LIMIT`.
  Migrations: `reports.0002_publications` (new tables and history triggers; fast), `api.0002_published_reports`
  (new link table; fast).
- Standard reports (#81, D-0174): ten report definitions shipped with the code (active roster, joins, drops and
  terminations, members by status and type, renewal status, requirement status by rule, non-compliant list,
  credentials expiring, letters in batch, committee rosters), written after every `migrate` as read-only reports
  shared with all staff in a "Standard reports" folder; staff copy one to change it; layers add theirs with
  `register_standard`. Migration: `reports.0003_standard_key` (a new nullable column with a unique index on
  `reports_report`, and the history triggers again; fast).
- Staff dashboard (#81, D-0175): a "Dashboard" panel on the admin home page with tiles from standard reports (members
  by status and type; joins, drops and renewals this year against the same day last year; requirements at risk), the
  work queue counts (moved from their own panel) and favourite reports; each user hides, reorders and adds tiles
  ("Arrange your tiles", "Add to dashboard" on a report); layers add tiles with `register_tile`. New standard report
  "Renewals by date range" and catalogue field `membership_terms.created_at`. Migration:
  `reports.0004_dashboard_layout` (a new table; fast).
- Reporting views for outside tools (#82, D-0176): `manage.py reporting_views enable --role ROLE` builds a
  `reporting` schema with one view per catalogue source (columns named by field key, former keys kept as copies,
  `_id` and `_<relation>_id` keys, `_about` and `_columns`) holding what that staff role may see, granted to a
  no-login database role; rebuilt after every `migrate`, nightly and when the role changes; `refresh`, `list`,
  `columns`, `disable`. Off unless turned on. Migration: `reports.0005_reporting_schema` (a new table; fast).
- Operating (fiscal) year (#99, D-0177): new setting `OPEN_AMS_OPERATING_YEAR_START` (`MM-DD`, default `01-01`, the
  calendar year); relative dates `this_operating_year` and `last_operating_year` next to the calendar ones (whose
  labels now show the dates they cover); the joins, drops, renewals and certificates-issued standard reports default to
  the operating year, and the dashboard tiles read "Joins in 2026–27" with the year's dates. Migrations: none.
- Demo mail catcher (#104, D-0179): a `mailpit` service (Mailpit 1.34) behind the Compose profile `demo` in
  `deploy/compose/`, for demo and test installs: it keeps every message instead of sending it, its inbox published
  on the server's loopback only (read through an SSH tunnel); `web` and `worker` wait for it when it runs. A demo
  email block in `env.example`, an optional `mailpit.env` (`mailpit.env.example`) to relay chosen addresses, such as
  the owner's own, to a real SMTP server, and a "Demo install" section in the install guide. `tools/compose-smoke.sh`
  now runs the `demo` profile and checks the inbox and the relay. App code and migrations: none.
- Development aids (#112): Mailpit in `compose.dev.yaml` (SMTP 1025, inbox on http://localhost:8025; the dev
  database is now published on 127.0.0.1 only too), a `justfile` of everyday commands (`up`, `dev`, `reset`, `demo`,
  `scratch-db`, `drop-db`, `check`, `test`, `mail`, `hooks`) and `tools/webhook-catcher.py` (prints published-report
  webhook pushes and checks their signature). App code and migrations: none.
