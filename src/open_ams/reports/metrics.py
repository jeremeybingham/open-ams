# SPDX-License-Identifier: AGPL-3.0-or-later
"""The reports module's gauge for ``/metrics`` (D-0099, D-0144): report runs by how they ran and their state."""

from django.db.models import Count

from open_ams.observability import register_gauge
from open_ams.reports.models import ReportRun


def _runs():
    for row in ReportRun.objects.values("mode", "state").annotate(n=Count("pk")).order_by():
        yield (row["mode"], row["state"]), row["n"]


register_gauge("open_ams_report_runs", "Report runs by how they ran and their state", ["mode", "state"], _runs)
