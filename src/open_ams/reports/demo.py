# SPDX-License-Identifier: AGPL-3.0-or-later
"""Demo reports (D-0137, D-0171): a summary of memberships by type and status with subtotals, shared with all staff
and starred, and a list of recent joiners with a "joined since" parameter in the Renewals folder, added to the staff
user's dashboard (D-0175) with the drops tile hidden. Each is run once,
so the run log has rows. The summary is published as ``memberships-by-type`` (D-0173), fetched once, with a webhook
target and one delivered push (made as a record: nothing is sent).

Runs after the lists step (its folders).
"""

import datetime

from django.utils import timezone

from open_ams.demo import Demo, register
from open_ams.lists.models import Folder, Sharing
from open_ams.reports import dashboard, publishing, service
from open_ams.reports import definition as spec
from open_ams.reports.models import DeliveryState, Favourite, Report, WebhookDelivery, WebhookTarget


@register(
    "reports",
    fills=[  # not reports.Report: migrate writes the standard reports (D-0174)
        "reports.Favourite", "reports.ReportRun", "reports.Publication", "reports.PublishedRun",
        "reports.WebhookTarget", "reports.WebhookDelivery", "reports.DashboardLayout",
    ],
)  # fmt: skip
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
    dashboard.change(user, "add", str(joiners.pk))
    dashboard.change(user, "hide", "drops")
    for report in (summary, joiners):
        service.run(user, report.definition, report=report, background_ok=False)
    published = publishing.publish(user, key="memberships-by-type", report=summary, max_age_minutes=60)
    run = publishing.fetch(published, publishing.parameters_from(published, {})).run
    target = WebhookTarget.objects.create(publication=published, url="https://hooks.example.org/open-ams")
    WebhookDelivery.objects.create(
        target=target, run=run, state=DeliveryState.DELIVERED, attempts=1, last_status=200,
        delivered_at=timezone.now(),
    )  # fmt: skip
    demo.count("reports", Report.objects.count())
