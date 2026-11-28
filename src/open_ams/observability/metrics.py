# SPDX-License-Identifier: AGPL-3.0-or-later
"""Prometheus metrics (D-0099, D-0144), served at ``/metrics`` to a scraper holding ``OPEN_AMS_METRICS_TOKEN``.

Two kinds:

- **Request counters**, kept in each process: ``open_ams_http_requests_total`` (method, route, status) and
  ``open_ams_http_request_duration_seconds`` (method, route). Labels are URL patterns, never paths, so they hold no
  record identifiers and stay few. With several web processes (gunicorn workers) set ``PROMETHEUS_MULTIPROC_DIR`` to
  an empty directory shared by them, so a scrape adds up every process's counts.
- **Gauges read from the database** at each scrape, registered by modules with ``register_gauge``: job queue depth
  and failures (``open_ams.jobs``), messages by status (``open_ams.notifications``), open work queue items by kind
  (``open_ams.attention``). They are the same whichever process answers.
"""

import os
from collections.abc import Callable, Iterable
from dataclasses import dataclass

from prometheus_client import REGISTRY, CollectorRegistry, Counter, Histogram, generate_latest
from prometheus_client.core import GaugeMetricFamily
from prometheus_client.multiprocess import MultiProcessCollector

REQUESTS = Counter("open_ams_http_requests", "HTTP requests answered", ["method", "route", "status"])
LATENCY = Histogram(
    "open_ams_http_request_duration_seconds",
    "Time to answer an HTTP request",
    ["method", "route"],
    buckets=(0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10),
)
METHODS = frozenset({"GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"})


def observe_request(method: str, route: str, status: int, seconds: float) -> None:
    method = method if method in METHODS else "other"
    REQUESTS.labels(method, route, str(status)).inc()
    LATENCY.labels(method, route).observe(seconds)


@dataclass(frozen=True)
class Gauge:
    name: str
    documentation: str
    labels: tuple[str, ...]
    read: Callable[[], Iterable[tuple[tuple[str, ...], float]]]


_gauges: dict[str, Gauge] = {}


def register_gauge(
    name: str,
    documentation: str,
    labels: Iterable[str],
    read: Callable[[], Iterable[tuple[tuple[str, ...], float]]],
) -> None:
    """Add a gauge read at each scrape: ``read()`` returns ``(label values, value)`` pairs. Labels must never hold
    personal data or record identifiers (D-0099); use kinds and statuses."""
    if not name.startswith("open_ams_"):
        raise ValueError(f"metric names start with open_ams_: {name}")
    _gauges[name] = Gauge(name, documentation, tuple(labels), read)


class _DatabaseGauges:
    def collect(self):
        for gauge in _gauges.values():
            family = GaugeMetricFamily(gauge.name, gauge.documentation, labels=gauge.labels)
            for label_values, value in gauge.read():
                family.add_metric(list(label_values), value)
            yield family


def exposition() -> bytes:
    """The metrics in Prometheus's text format."""
    if os.environ.get("PROMETHEUS_MULTIPROC_DIR"):
        requests = CollectorRegistry()
        MultiProcessCollector(requests)
    else:
        requests = REGISTRY
    database = CollectorRegistry()
    database.register(_DatabaseGauges())
    return generate_latest(requests) + generate_latest(database)
