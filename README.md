# open-ams

[![CI](https://github.com/jeremeybingham/open-ams/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/jeremeybingham/open-ams/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/tag/jeremeybingham/open-ams?sort=semver&label=release)](https://github.com/jeremeybingham/open-ams/tags)
[![License: AGPL-3.0-or-later](https://img.shields.io/badge/license-AGPL--3.0--or--later-blue)](LICENSE)
[![Python 3.14](https://img.shields.io/badge/python-3.14-3776AB?logo=python&logoColor=white)](pyproject.toml)
[![Django 6.1](https://img.shields.io/badge/django-6.1-092E20?logo=django&logoColor=white)](https://www.djangoproject.com/)
[![Wagtail 7.4](https://img.shields.io/badge/wagtail-7.4-43B1B0?logo=wagtail&logoColor=white)](https://wagtail.org/)
[![Container images: GHCR](https://img.shields.io/badge/images-ghcr.io-2496ED?logo=docker&logoColor=white)](https://github.com/jeremeybingham?tab=packages&repo_name=open-ams)
[![Status: pre-1.0](https://img.shields.io/badge/status-pre--1.0-orange)](#trying-it)

An open-source association management system (AMS) built with Django, PostgreSQL and Wagtail: member records,
groups and committees, memberships and dues, requirements tracking, events and education, a member portal and a
website, with a thin accounting layer that hands off to QuickBooks or similar. Industry needs are added by optional
layers; the first is for REALTOR® associations (NAR M1/NRDS).

It seeks to be a free alternative to the systems associations are often locked into: free in the open-source
sense, with no license fee and the freedom to run, study, change and share it (AGPL-3.0). Its principles: **staff
first**; **use what works** (a thin layer over QuickBooks, Mailchimp and other specialized tools, keeping their work
tied together); **customize as needed**, with changes easy to share; **reduce complexity**, with the simplest
solution as the default; **remember what works and repeat it**, because associations run on annual schedules; and
on a technical level, **above all, interoperability**: every important record can be read and changed through the
API, under the same rules as the screens, and the system is open to development and instrumented for it from the
start ([`docs/plan/03-product.md`](docs/plan/03-product.md), D-0183, D-0196). The screens are one interface over
that API and database, not the only one: almost all of the interface is ultimately optional, and a custom add-on can
wrap any core function in its own interface or use only the parts it needs.

It is built on Python, Django and Wagtail: widely used, long-lived open-source projects run by non-profit
foundations and community teams, used by organizations such as Instagram, Mozilla, NASA and the NHS (the reasons are
in [`docs/plan/04-architecture.md`](docs/plan/04-architecture.md)).

It is meant to run on a single server for a small association and on Kubernetes for larger or hosted installs. A
minimal install serving a website and about 5,000 members needs one small server: about $30 to $35 a month in
hosting, email and backups, with a target of under $50 (the estimate is in
[`docs/plan/03-product.md`](docs/plan/03-product.md), "What it costs to run").

**Status: v0.3 done.** The v0.1 skeleton (people, groups, logins, portal, staff shell, the one-server
install), v0.2 (memberships, applications, requirements, letters, saved lists, the report builder, published
reports, the dashboard, the first API) and v0.3 (the public website, theme settings, the member directory) are
done; the latest release is 0.2.0. Next is v0.3.1, a polish of the staff admin, then v0.3.2, the everyday staff jobs that are still missing (adding
and editing people, organizations and memberships by hand, imports, merges, groups; D-0198), then v0.4, money, once the accountant's review is in. The plan starts at
[`docs/plan/00-plan-for-the-plan.md`](docs/plan/00-plan-for-the-plan.md), the build order is in
[`docs/plan/12-roadmap.md`](docs/plan/12-roadmap.md) and decisions are in [`docs/decisions.md`](docs/decisions.md).
It is **pre-1.0 and not ready for real member data**: there is no money handling yet, and data formats and
settings may still change between releases.

## Trying it

- **On a server, with invented data:** the one-server Docker Compose install has a demo setup with a mail catcher
  instead of real email; see [Demo install](deploy/compose/README.md#demo-install) in
  [`deploy/compose/README.md`](deploy/compose/README.md).
- **From a checkout, to work on it:** see "Build and test" in [`AGENTS.md`](AGENTS.md) (Python through `uv`, a local
  PostgreSQL in Docker; `just demo` fills it with an invented association).

## Contributing

Issues and pull requests are welcome. Every commit is signed off under the
[Developer Certificate of Origin](https://developercertificate.org/) (`git commit -s`); there is no contributor
agreement. The rules the code follows are in [`AGENTS.md`](AGENTS.md); decisions and their reasons are in
[`docs/decisions.md`](docs/decisions.md). Use invented data in issues and pull requests, never real member data.

## Security

Please report vulnerabilities privately, as described in [`SECURITY.md`](SECURITY.md); not in a public issue.

## Accessibility

We aim for WCAG 2.2 AA. What we check, what we know is missing and how to report a barrier are in
[`ACCESSIBILITY.md`](ACCESSIBILITY.md).

## License

AGPL-3.0-or-later; see [`LICENSE`](LICENSE). REALTOR® is a registered collective membership mark of the National
Association of REALTORS®; this project is not affiliated with or endorsed by it.
