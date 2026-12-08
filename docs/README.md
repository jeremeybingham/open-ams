# Documentation

## Pages by topic

| Topic | Page |
|---|---|
| The planning process: sessions and their questions | [`plan/00-plan-for-the-plan.md`](plan/00-plan-for-the-plan.md) |
| Summary of the market research PDF, and which claims to check | [`plan/01-research-summary.md`](plan/01-research-summary.md) |
| What a competitive AMS needs, and what we must plan for | [`plan/02-what-a-competitive-ams-needs.md`](plan/02-what-a-competitive-ams-needs.md) |
| Product definition: mission and principles, the API as the interface, what it costs to run, users, size, scope, license, tenancy | [`plan/03-product.md`](plan/03-product.md) |
| Architecture and stack: why Python, Django and Wagtail, versions, layout, staff shell, jobs, services | [`plan/04-architecture.md`](plan/04-architecture.md) |
| Modules, layers, extension points; people, organizations, groups, federation, merge, import | [`plan/05-modules-and-data-model.md`](plan/05-modules-and-data-model.md) |
| Memberships: types, lifecycle, terms, applications; requirement rules, evidence, credentials, letters | [`plan/06-memberships-and-requirements.md`](plan/06-memberships-and-requirements.md) |
| Money (provisional): customer ledger, bill runs, payments, postings to the accounting package, NAR eCommerce | [`plan/07-money.md`](plan/07-money.md) |
| Money: the decisions for the accountant to approve or change, item by item (gates v0.4) | [`plan/07-money-accountant-review.md`](plan/07-money-accountant-review.md) |
| Events, courses, registration, credits, check-in; sending email (message records, delivery backends), templates, preferences, list sync, iCal | [`plan/08-events-and-communications.md`](plan/08-events-and-communications.md) |
| Staff member page, work queues, reporting catalogue, saved lists, report builder, JSON output and published reports, dashboards; member and broker portal, website, theming, accessibility, logins, SSO | [`plan/09-experience-and-reporting.md`](plan/09-experience-and-reporting.md) |
| REALTOR® layer: M1 adapters and mock, mapping, field rights, sync, COE and Fair Housing, licences, offices and DR dues, eCommerce, MLS, RPAC, Find a REALTOR® | [`plan/10-realtor-layer.md`](plan/10-realtor-layer.md) |
| Deployment (Compose, Helm, hosted kit), backups, upgrades, monitoring, security baseline, personal data, PCI, CI, load target; permissions (roles, field policy, record scopes), API clients, retention | [`plan/11-operations.md`](plan/11-operations.md) |
| Roadmap: milestones v0.1 to v1.0 (website and directory is v0.3, D-0178; Integrations is v0.6, D-0184), the v0.1, v0.2, v0.3 and v0.3.2 issues (v0.3 scope D-0185; staff essentials D-0198), definition of done, pilot, going public, M1 mock repo, later features | [`plan/12-roadmap.md`](plan/12-roadmap.md) |
| How-to guide for people who run open-ams: a demo system, first-run setup, people and organizations, memberships and applications, with screenshots | [`guide/README.md`](guide/README.md) |
| Installing on one server with Docker Compose; demo installs with a mail catcher; upgrades; backups and restore | [`../deploy/compose/README.md`](../deploy/compose/README.md) |
| Theming the portal and the website: the theme setting, contrast checks, template overrides and the templates safe to override | [`theming.md`](theming.md) |
| Load test results: response times at the peak hour, footprint of one install, the minimum server | [`load-test.md`](load-test.md) |
| Accessibility statement: the WCAG target, what is checked, known limitations, how to report a barrier | [`../ACCESSIBILITY.md`](../ACCESSIBILITY.md) |
| Developer notes: adding a module or a layer (every registry and extension point) | [`dev/adding-a-module.md`](dev/adding-a-module.md) |
| Developer notes: the repository layout, module by module | [`dev/layout.md`](dev/layout.md) |
| Developer notes: all commands, settings, CI, release images and releases by hand | [`dev/commands.md`](dev/commands.md) |
| Developer notes: running tests, browser tests, fixtures and known traps | [`dev/testing.md`](dev/testing.md) |
| Decisions and their reasons | [`decisions.md`](decisions.md) |
| NAR M1 data reference and market research (source material) | Not in this repo and not public (D-0127, D-0181): kept in the owner's private docs repository; research summary in `plan/01-research-summary.md` |


## When you change something, check these

| You change | Check |
|---|---|
| A decision | a new entry in `decisions.md` (supersede, never edit); the session document that raised it |
| A session's scope or order | the session table in `plan/00-plan-for-the-plan.md` |
| Build commands, layout, CI | `AGENTS.md` (short); `dev/commands.md`, `dev/layout.md`; `CLAUDE.md`; this index |
| An extension point or registry a module uses | `dev/adding-a-module.md` |
| A test helper, or a trap a test ran into | `dev/testing.md` |
| A setting or environment variable | the docstring in `src/open_ams/settings.py`; `dev/commands.md` "Settings" (and `AGENTS.md` for the main ones); `../CHANGELOG.md` |
| Any feature, migration or setting that ships | a line in `../CHANGELOG.md` (D-0098, D-0113) |
| A catalogue field or relation key | never rename or remove it silently: keep the old key in `former_keys` (D-0070, D-0131); `../CHANGELOG.md` |
| A permission codename or a record scope key | roles hold them by name: a rename needs a data migration that moves them (D-0098, D-0132); `../CHANGELOG.md` |
| A model (new or with new kinds of rows) | its module's `demo.py` step, or the list of models the demo leaves empty in `../tests/demo/test_demo.py` (D-0113, D-0137) |
| A template listed as safe to override in `theming.md` (name, blocks, context) | `theming.md`; a line in `../CHANGELOG.md` (D-0187) |
| A file that cannot carry an SPDX header | `../REUSE.toml` (D-0116, D-0124) |
| Accessibility checks, a known limitation fixed or found | `../ACCESSIBILITY.md` (D-0194) |
| A page added, renamed or removed | this index; `AGENTS.md` "Finding things" |
