# open-ams

An open-source association management system (AMS) built with Django, PostgreSQL and Wagtail: member records,
groups and committees, memberships and dues, requirements tracking, events and education, a member portal and a
website, with a thin accounting layer that hands off to QuickBooks or similar. Industry needs are added by optional
layers; the first is for REALTOR® associations (NAR M1/NRDS).

It seeks to be a free alternative to the systems associations are often locked into. Its principles: **staff
first**; **use what works** (a thin layer over QuickBooks, Mailchimp and other specialized tools, keeping their work
tied together); **customize as needed**, with changes easy to share; **reduce complexity**, with the simplest
solution as the default; **remember what works and repeat it**, because associations run on annual schedules; and
on a technical level, **above all, interoperability**: the association's data is reachable and transformable through
standard APIs, and the system is open to development and instrumented for it from the start
([`docs/plan/03-product.md`](docs/plan/03-product.md), D-0183).

It is meant to run on a single server for a small association and on Kubernetes for larger or hosted installs.

**Status: v0.3 done.** The v0.1 skeleton (people, groups, logins, portal, staff shell, the one-server
install), v0.2 (memberships, applications, requirements, letters, saved lists, the report builder, published
reports, the dashboard, the first API) and v0.3 (the public website, theme settings, the member directory) are
done; the latest release is 0.2.0. Next is v0.4, money, once the accountant's review is in. The plan starts at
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
