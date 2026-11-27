# open-ams

An open-source association management system (AMS) built with Django, PostgreSQL and Wagtail: member records,
groups and committees, memberships and dues, requirements tracking, events and education, a member portal and a
website, with a thin accounting layer that hands off to QuickBooks or similar. Industry needs are added by optional
layers; the first is for REALTOR® associations (NAR M1/NRDS).

It is meant to run on a single server for a small association and on Kubernetes for larger or hosted installs.

**Status: planning.** No code yet. Start with [`docs/plan/00-plan-for-the-plan.md`](docs/plan/00-plan-for-the-plan.md);
decisions so far are in [`docs/decisions.md`](docs/decisions.md).

## License

AGPL-3.0; see [`LICENSE`](LICENSE). Contributions are signed off under the Developer Certificate of Origin
(`git commit -s`).
