# open-ams

An open-source association management system (AMS) built with Django, PostgreSQL and Wagtail: member records,
groups and committees, memberships and dues, requirements tracking, events and education, a member portal and a
website, with a thin accounting layer that hands off to QuickBooks or similar. Industry needs are added by optional
layers; the first is for REALTOR® associations (NAR M1/NRDS).

It is meant to run on a single server for a small association and on Kubernetes for larger or hosted installs.

**Status: v0.2 done.** The v0.1 skeleton (people, groups, logins, portal, staff shell, the one-server
install) and v0.2 (memberships, applications, requirements, letters, saved lists, the report builder, published
reports, the dashboard, the first API) are done; no release yet. Next is v0.3, the website and member directory; money (now v0.4) waits for the accountant's review. The plan starts at
[`docs/plan/00-plan-for-the-plan.md`](docs/plan/00-plan-for-the-plan.md), the build order is in
[`docs/plan/12-roadmap.md`](docs/plan/12-roadmap.md) and decisions are in [`docs/decisions.md`](docs/decisions.md).
To work on it, see "Build and test" in [`AGENTS.md`](AGENTS.md). To try it on a server with Docker Compose, see
[`deploy/compose/README.md`](deploy/compose/README.md).

## License

AGPL-3.0; see [`LICENSE`](LICENSE). Contributions are signed off under the Developer Certificate of Origin
(`git commit -s`).
