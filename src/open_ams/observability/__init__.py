# SPDX-License-Identifier: AGPL-3.0-or-later
"""Monitoring (D-0099, D-0144): JSON logs with request and user IDs, Prometheus metrics, health and readiness checks,
and an optional Sentry-compatible error service, none of them carrying personal data.

- ``logs``: the JSON log formatter and the filter that adds the request ID, user ID and route to every line.
- ``middleware``: ``Probes`` answers ``/healthz``, ``/readyz`` and ``/metrics`` before anything else runs;
  ``RequestContext`` gives each request its ID, writes one access line and counts it.
- ``metrics``: request counters, and ``register_gauge`` for a module's own counts read from the database at scrape
  time (``open_ams.jobs`` and ``open_ams.notifications`` register theirs in their ``metrics.py``).
- ``errors``: Sentry set-up with an allow-list scrubber.
"""

from open_ams.observability.metrics import register_gauge

__all__ = ["register_gauge"]
