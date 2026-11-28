# SPDX-License-Identifier: AGPL-3.0-or-later
"""The reports module's gauges for ``/metrics`` (D-0099, D-0144): report runs by how they ran and their state;
published reports running or stopped and webhook pushes by state (D-0173)."""

from django.db.models import Count

from open_ams.observability import register_gauge
from open_ams.reports.models import Publication, ReportRun, WebhookDelivery


def _runs():
    for row in ReportRun.objects.values("mode", "state").annotate(n=Count("pk")).order_by():
        yield (row["mode"], row["state"]), row["n"]


register_gauge("open_ams_report_runs", "Report runs by how they ran and their state", ["mode", "state"], _runs)


def _publications():
    yield ("running",), Publication.objects.filter(stopped_at__isnull=True).count()
    yield ("stopped",), Publication.objects.filter(stopped_at__isnull=False).count()


def _deliveries():
    for row in WebhookDelivery.objects.values("state").annotate(n=Count("pk")).order_by():
        yield (row["state"],), row["n"]


register_gauge("open_ams_report_publications", "Published reports, running or stopped", ["state"], _publications)
register_gauge(
    "open_ams_report_webhook_deliveries", "Webhook pushes of published runs by state", ["state"], _deliveries
)
