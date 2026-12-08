# Adding a module or a layer

How a new module (a Django app under `src/open_ams/`) or a layer plugs into the platform: jobs, history, reporting,
permissions, notifications, the staff screens, the portal, the website and the extension points. The rules these
follow are in `AGENTS.md` "Rules that must hold"; where each module lives is in [`layout.md`](layout.md).

A module is a Django app under `src/open_ams/<module>/`, listed in `INSTALLED_APPS`; if it is one of the
ordered core modules its place in the import-linter layers contract already exists (D-0024). Its background jobs go in
its `tasks.py` using `open_ams.jobs` (`@task`, `@schedule`); data it must prune registers with `register_pruner`.
Its models get change history with `@open_ams.history.track()` (then `makemigrations` adds the event model and triggers).
What it offers for reporting goes in its `catalogue.py` (`open_ams.reporting.register`, or `extend` from a layer); field
keys are public, so a rename keeps the old key in `former_keys`; mark non-personal fields `personal=False` and
D-0101's fields `sensitive=True`. A computed field that depends on today uses a database
function, not Python's date: the reporting views fix their SQL when built (D-0176). Its permissions go in its models' `Meta.permissions`; in its `access.py` it grants
them to the starter roles (`open_ams.permissions.grant`) and registers field rules (`FieldRule`, `sync_only`) and
record scopes (`Scope`); `manage.py check` (`permissions.E001`) catches unknown names. API clients see a field only
when its rule lists `Actor.API_CLIENT`, and may be limited only to scopes that list it; an API resource (what a
client's access names) is registered with `open_ams.api.resources.register_resource` (D-0172). A list staff may change is
a model on `open_ams.core.models.CodeList` with starter entries from a data migration; a record staff may extend
inherits `HasCustomFields`, and a sensitive field stays hidden until a `SensitiveField` row turns it on (D-0133).
The messages it sends are kinds registered in its `notifications.py` (`open_ams.notifications.register_kind`), with
default templates in `templates/notifications/<kind>/`; it sends with `open_ams.notifications.send(kind, to=...,
data=...)` (D-0062, D-0139).
Counts worth watching (queue depths, failures) go in its `metrics.py` with `open_ams.observability.register_gauge`,
imported from its `AppConfig.ready`; labels are kinds and statuses, never record IDs. Its log lines carry IDs and
counts, never names or addresses; extra values go in `extra={"fields": {...}}` (D-0099, D-0144).
What needs a person (items for the "Needs attention" queue) goes in its `attention.py`
(`open_ams.attention.register_source(QueueSource(kind, label, permission, items))`; items read through `scoped`, oldest
first, titles without names; D-0163).
What it can import goes in its `imports.py` (`open_ams.imports.register_importer`, `register_mapping`; D-0136). An importer reads the run being applied with `open_ams.imports.current_run()` to link what it creates (D-0166).
Its demo records go in its `demo.py` (`@open_ams.demo.register(key, fills=[...])`, D-0137); `tests/demo` fails when
one of its models gets no demo rows.
Its staff screens are Django views inside the Wagtail admin (D-0138): URLs and a menu item in its `wagtail_hooks.py`
(`register_admin_urls`, `register_admin_menu_item`), views on Wagtail's base views, every check through the permission
service. Where the item sits in the sidebar (a group, its short label and icon) is set in `open_ams/branding/menu.py`;
an item not named there stays at the top level. A panel or tab on the member page is registered from its `AppConfig.ready` with
`open_ams.people.staff.register_member_panel` (see `open_ams/groups/staff.py`); `register_organization_panel` does the same
for the organization page (see `open_ams/memberships/staff.py`).
A screen for a model is a Wagtail `ModelViewSet` with `permission_policy = ServicePermissionPolicy(Model)` from
`open_ams.permissions.wagtail` (see `open_ams/memberships/wagtail_hooks.py`).
Adding a page type for the website (D-0185): a Wagtail `Page` subclass in `open_ams/website/models.py` (or a layer's
own app) with `parent_page_types`/`subpage_types`, and a template that extends `website/base.html` and fills its
`content` block (the base sets the language, title, skip link, header and footer; no inline scripts or styles,
D-0143). Add its page to `tests/website/test_accessibility.py` (axe and CSP). Serving goes through
`open_ams.website.views.serve`, which checks `OPEN_AMS_WEBSITE` on every request; its URLs match every path, so new
app URLs go before it in `open_ams/urls.py`.
Page bodies are built from the blocks in `open_ams/website/blocks.py` (D-0186). A page type with block fields uses
`open_ams.website.page_forms` as its `base_form_class` (the heading-order check of `open_ams.website.headings`,
D-0194); a block whose template writes a heading adds its level to `headings.BLOCK_HEADINGS`; an image needs alt text
or the decorative mark. A block that shows records reads them
through the permission service as a website visitor (`visitor(request.user)`): it sees only fields whose rule lists
`Actor.VISITOR` and rows of scopes registered for that actor (`public_groups`, `public_group_terms`). Video players
come only from `WEBSITE_EMBED_FRAMES`, in our own frame (`open_ams/website/embeds.py`); a page holding one widens
its `frame-src` to those hosts. Menus are `website.Menu` snippets (main, footer), footer contact `FooterSettings`.
What a request may see of the page tree is `open_ams.website.visibility.visible_pages(request)` (search uses it; the
sitemap lists only pages with no restriction); a new kind of page restriction must hold there. Members-only pages
(D-0189) are `website.MembersOnly` rules, each on a Wagtail "logged-in users" restriction of its own; who is admitted
is `open_ams.website.members_only.admits` (the member's own scopes), checked on serving by a `before_serve_page`
hook and in search by `visibility.passes`. Page and collection rights of the starter roles (executive, website
editor) are installed by `open_ams.website.roles` after `migrate`, since `grant()` carries only plain permissions. Absolute
addresses for sharing and the sitemap come from `open_ams.website.seo.absolute` (`OPEN_AMS_BASE_URL`, else the
request), never Wagtail's `get_full_url` (the Site's host name is `localhost` on an untouched install). `/search/`,
`/sitemap.xml` and `/robots.txt` sit before the page pattern, so a page slugged `search` at the top is not reachable.
Form pages (D-0190) are `website.FormPage` on Wagtail's form builder; `open_ams.website.forms.serve` runs the spam
checks of `open_ams.website.spam` (honeypot, signed fill time, per-address rate limit in the cache) before storing a
`FormSubmission`; reading submissions needs `website.view_form_submissions` (a `filter_form_submissions_for_user`
hook) besides page rights; each form prunes its own submissions (`retention.py`).
Public pages are kept in the page cache (`open_ams.website.cache`, D-0192) for visitors without a session: a new
page type or block whose output depends on the visitor, the date or a query string must make its answer private
(set `request.website_private`), and a block showing records of another model adds that model's label to
`cache.WATCHED_LABELS` so a change empties the cache. Uploaded files go through Django's default storage (the volume,
or a private bucket with `OPEN_AMS_S3_BUCKET`): open them with `.open()`, never `.path`, and serve them from a view
that checks who may read them; only image renditions answer at `/media/images/` (`open_ams.website.media`).
The member directory (D-0193) reads as its own actor (`directory_reader()`): a field appears among those staff may
choose only when its rule lists `Actor.DIRECTORY`, and people come only from the `directory_*` scopes in
`open_ams/directory/access.py`. A layer adds a directory filter with
`open_ams.directory.registry.register_directory_search(DirectorySearch(key, label, apply, choices, public))` from its
`AppConfig.ready` (keys `q`, `type`, `page`, `limit`, `offset` are taken). A module adds a section to the portal's
profile page with `open_ams.portal.registry.register_profile_section` (see `open_ams/directory/portal.py`).
A layer adds membership eligibility checks, benefit flags, types, validators and application checks through
`open_ams.memberships.registry` (`register_check`, `register_benefit`, `register_type`, `register_validator`,
`register_application_check`: runs on submission and before approval, returns a reason or `None`, never rejects);
`migrate` creates its types once and never overwrites them (D-0153). A layer checks credentials with outside issuers (a licence
board) by registering an adapter with `open_ams.requirements.credentials.register_adapter(CredentialAdapter(key,
label, run, types))`; `run` returns a `CheckResult` and raises when the issuer cannot be reached (D-0165). A layer adds a requirement rule
type with `open_ams.requirements.rules.register_rule_type(RuleType(key, label, evaluate, needs))`; `evaluate(person,
rule, window)` returns an `Outcome` (D-0167). A module or layer adds a good-standing check with `open_ams.documents.registry.register_standing_check(StandingCheck(key,
label, check))` (returns a reason or `None`) and a letter or certificate with `register_kind(DocumentKind(...))` (D-0169).
A module or layer adds a relative date to the filter language with
`open_ams.reporting.filters.register_relative_date(RelativeDate(key, label, resolve, ...))` (`resolve(today, arg)`
returns the first and last day), a standard report with
`open_ams.reports.standard.register_standard(StandardReport(key, name, description, definition))` (written
read-only after every `migrate`, D-0174), a dashboard tile with
`open_ams.reports.dashboard.register_tile(Tile(key, label, report=STANDARD_KEY))` (or `template`, `context`,
`shown` for a tile of its own; D-0175) and a bulk action on saved lists with
`open_ams.lists.actions.register_action(BulkAction(key, label, sources, permissions, form, describe, run))`; nothing
runs before staff confirm the description and row count (D-0170).
A layer maps its status codes onto the core states with
`register_status_codes` and reacts to moves through `open_ams.memberships.signals.status_changed` (D-0161). A catalogue field holding a row's in-force
dates is marked `dated=True` (D-0152). A tracked model with a `ParentalKey` passes `event_fields` to
`history.track` so its event model gets a plain foreign key instead.
Colours on portal and website pages come from the custom properties (`--portal-*`, `--site-*`) the theme sets
(D-0187); a new pair of theme colours on a page joins `open_ams.portal.theme.PAIRS` so its contrast is checked. A
template listed in `docs/theming.md` as safe to override keeps its name, blocks and context, or the change goes in the
release notes.
Its member portal pages are views under its own URLs on the `portal/base.html` template, registered from its
`AppConfig.ready` with `open_ams.portal.register_page(PortalPage(...))` so they appear in the portal navigation; they
read and write only through the permission service with the `member(user)` subject (D-0142).
