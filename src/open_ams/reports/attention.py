# SPDX-License-Identifier: AGPL-3.0-or-later
"""The reports' work queue source (D-0171): reports the upgrade check found no longer valid, for their owners to fix
(or anyone who may change reports, for reports whose owner left)."""

from django.urls import reverse
from django.utils.translation import gettext_lazy as _

from open_ams.attention import Item, QueueSource, register_source
from open_ams.permissions import Subject
from open_ams.reports.models import Report


def _invalid(subject: Subject):
    found = Report.objects.exclude(problem="").order_by("updated_at", "pk")
    if subject.user is not None and not subject.user.is_superuser:
        found = found.filter(owner=subject.user) | found.filter(owner__isnull=True)
    for report in found:
        yield Item(
            key=str(report.pk),
            title=_("Report %(id)s no longer runs") % {"id": report.pk},
            since=report.updated_at,
            url=reverse("open_ams_reports:edit", args=[report.pk]),
            detail=report.problem,
        )


register_source(QueueSource("invalid_reports", _("Reports to fix"), "reports.change_report", _invalid, order=420))
