<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->
# Security policy

open-ams holds personal data about an association's members, so we take reports seriously and thank everyone who
sends one.

## Reporting a vulnerability

Please report it **privately**, through GitHub's private vulnerability reporting: on this repository, open the
**Security** tab and choose **Report a vulnerability**. Do not open a public issue, pull request or discussion about it.

Tell us what you found, the version or commit, how to reproduce it, and what an attacker could do with it. Use invented
data in your report; never send real member data.

## What happens next

- We acknowledge the report within **7 days**.
- Within **30 days** we tell you whether we accept it, how severe we think it is and when we expect a fix.
- We fix it in a private fork, publish a release and a GitHub security advisory together, and credit you there unless
  you would rather not be named.
- Please give us **90 days** from your report before you publish anything, or until the fix is out if that is
  sooner. If we need longer we will say why and agree a date with you.

## Supported versions

Until 1.0, only the latest release gets security fixes; upgrade to it to get them. Before the first release (v0.1),
`main` is the only supported version. From 1.0 this table will list the supported release lines.

| Version | Security fixes |
|---|---|
| latest release | yes |
| older releases | no |

## Scope

In scope: this repository's code (the core `open_ams` and the `open_ams_realtor` layer) as installed by its own
documentation. Out of scope: a deployment's own server, proxy, TLS and email settings, and third-party packages
(report those to their maintainers; tell us too if open-ams uses them in an unsafe way).

## What the app does by default

The security baseline is decision D-0100 (passwords, MFA for staff, lockout, session lengths, secure cookies, headers,
CI scanning) and D-0143 (the headers in detail: HSTS, the Content Security Policy, frame and referrer policies). See
[`docs/decisions.md`](docs/decisions.md) and [`docs/plan/11-operations.md`](docs/plan/11-operations.md).
