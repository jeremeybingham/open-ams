# SPDX-License-Identifier: AGPL-3.0-or-later
"""Demo reports (D-0137, D-0171): a summary of memberships by type and status with subtotals, shared with all staff
and starred, and a list of recent joiners with a "joined since" parameter in the Renewals folder. Each is run once,
so the run log has rows.

Runs after the lists step (its folders).
"""

import datetime

from open_ams.demo import Demo, register
from open_ams.lists.models import Folder, Sharing
from open_ams.reports import definition as spec
from open_ams.reports import service
from open_ams.reports.models import Favourite, Report


@register("reports", fills=["reports.Report", "reports.Favourite", "reports.ReportRun"])
def build(demo: Demo) -> None:
    user = demo.staff.user
    renewals = Folder.objects.filter(name="Renewals").first() or Folder.objects.create(name="Renewals")
    summary = Report.objects.create(
        name="Memberships by type and status", folder=renewals, owner=user, sharing=Sharing.STAFF,
        description="How many memberships of each type are in each status.",
        definition=spec.normalize({
            "version": spec.VERSION, "source": "memberships", "shape": "summary",
            "groups": [{"field": "type", "by": "value"}, {"field": "status", "by": "value"}],
            "summaries": [{"fn": "count", "label": "Memberships"}],
            "columns": [{"field": "person.member_number"}, {"field": "person.name"}, {"field": "status"}],
            "totals": {"subtotals": True, "grand_total": True},
        }),
    )  # fmt: skip
    since = (demo.today - datetime.timedelta(days=365)).isoformat()
    joiners = Report.objects.create(
        name="Recent joiners", folder=renewals, owner=user, sharing=Sharing.PRIVATE,
        definition=spec.normalize({
            "version": spec.VERSION, "source": "memberships", "shape": "list",
            "filter": {"all": [{"field": "joined_on", "op": "after", "value": {"param": "since"}}]},
            "columns": [{"field": "person.member_number"}, {"field": "person.name"}, {"field": "type"},
                        {"field": "joined_on", "label": "Joined"}],
            "sort": [{"by": "column", "index": 3, "desc": True}],
            "limit": 200,
            "parameters": [{"key": "since", "label": "Joined since", "default": since}],
        }),
    )  # fmt: skip
    Favourite.objects.create(user=user, report=summary)
    for report in (summary, joiners):
        service.run(user, report.definition, report=report, background_ok=False)
    demo.count("reports", Report.objects.count())
