# SPDX-License-Identifier: AGPL-3.0-or-later
"""The requirements module's gauge for ``/metrics`` (D-0099, D-0144): stored requirement statuses by rule code and
state."""

from django.db.models import Count

from open_ams.observability import register_gauge
from open_ams.requirements.models import RequirementStatus


def _statuses():
    rows = RequirementStatus.objects.values("rule__code", "state").annotate(n=Count("pk")).order_by()
    for row in rows:
        yield (row["rule__code"], row["state"]), row["n"]


register_gauge(
    "open_ams_requirement_statuses", "Stored requirement statuses by rule and state", ["rule", "state"], _statuses
)
