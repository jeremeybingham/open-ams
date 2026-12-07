# SPDX-License-Identifier: AGPL-3.0-or-later
"""The staffwork module's work queue source (D-0069, D-0205): open tasks past their due date. The item links to the
task; its title holds no task text (a task title may name a person)."""

import datetime
import zoneinfo

from django.conf import settings
from django.urls import reverse
from django.utils.translation import gettext_lazy as _

from open_ams import years
from open_ams.attention import Item, QueueSource, register_source
from open_ams.permissions import Subject
from open_ams.staffwork.models import Task


def _overdue(subject: Subject):
    today = years.today()
    zone = zoneinfo.ZoneInfo(settings.ASSOCIATION_TIME_ZONE)
    tasks = Task.objects.filter(done_at__isnull=True, due_date__lt=today).order_by("due_date", "pk")
    for task in tasks:
        since = datetime.datetime.combine(task.due_date, datetime.time.min, tzinfo=zone)
        yield Item(
            key=str(task.pk),
            title=_("Overdue task"),
            since=since,
            url=reverse("open_ams_staffwork:task", args=[task.pk]),
            detail=_("Due %(date)s") % {"date": task.due_date},
        )


register_source(QueueSource("overdue_tasks", _("Overdue tasks"), "staffwork.view_task", _overdue, order=250))
