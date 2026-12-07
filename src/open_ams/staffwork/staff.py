# SPDX-License-Identifier: AGPL-3.0-or-later
"""The notes and tasks panels on the member page and the organization page (D-0025, #187): notes pinned first with
author and date, and the record's open tasks, each with the links the staff user may follow."""

import datetime
from typing import Any

from django.http import HttpRequest
from django.urls import reverse
from django.utils.http import urlencode
from django.utils.translation import gettext_lazy as _

from open_ams import years
from open_ams.people.models import Organization, Person
from open_ams.people.staff import MemberPanel, register_member_panel, register_organization_panel
from open_ams.permissions import can, staff
from open_ams.staffwork import edit, links
from open_ams.staffwork.models import Note, Task

SHOWN_TASKS = 10


def _page(record: Any) -> str:
    name = "open_ams_people:member" if isinstance(record, Person) else "open_ams_people:organization"
    return reverse(name, args=[record.pk])


def _back(record: Any) -> str:
    return urlencode({"next": _page(record)})


def _kind(record: Any) -> str:
    return "person" if isinstance(record, Person) else "organization"


def notes(request: HttpRequest, record: Person | Organization) -> dict[str, Any] | None:
    subject = staff(request.user)
    if not can(subject, "staffwork.view_note"):
        return None
    back = _back(record)
    may_pin = can(subject, "staffwork.add_note")
    rows = []
    field = _kind(record)
    for note in Note.objects.filter(**{field: record}).select_related("author"):
        editable = edit.may_edit_note(subject, note) or can(subject, "staffwork.change_note")
        deletable = edit.may_edit_note(subject, note) or can(subject, "staffwork.delete_note")
        rows.append(
            {
                "note": note,
                "author": note.author.display_name if note.author else "",
                "edited": note.updated_at - note.created_at > datetime.timedelta(minutes=1),
                "edit_url": f"{reverse('open_ams_staffwork:note_edit', args=[note.pk])}?{back}" if editable else "",
                "delete_url": f"{reverse('open_ams_staffwork:note_delete', args=[note.pk])}?{back}"
                if deletable
                else "",
                "pin_url": f"{reverse('open_ams_staffwork:note_pin', args=[note.pk])}?{back}" if may_pin else "",
            }
        )
    add_url = ""
    if may_pin:
        add_url = f"{reverse('open_ams_staffwork:note_add', args=[field, record.pk])}?{back}"
    return {"rows": rows, "add_url": add_url}


def tasks(request: HttpRequest, record: Person | Organization) -> dict[str, Any] | None:
    subject = staff(request.user)
    if not can(subject, "staffwork.view_task"):
        return None
    open_tasks = Task.objects.filter(
        link_type=links.content_type(record), link_id=record.pk, done_at__isnull=True
    ).select_related("assignee")
    rows = [{"task": t, "url": reverse("open_ams_staffwork:task", args=[t.pk])} for t in open_tasks[:SHOWN_TASKS]]
    add_url = ""
    if can(subject, "staffwork.add_task"):
        link = urlencode({"link": f"{_kind(record)}:{record.pk}", "next": _page(record)})
        add_url = f"{reverse('open_ams_staffwork:task_add')}?{link}"
    return {"rows": rows, "more": open_tasks.count() - len(rows), "add_url": add_url, "today": years.today()}


def register() -> None:
    register_member_panel(MemberPanel("notes", _("Notes"), "staffwork/staff/notes_panel.html", notes, order=5))
    register_member_panel(MemberPanel("tasks", _("Tasks"), "staffwork/staff/tasks_panel.html", tasks, order=6))
    register_organization_panel(MemberPanel("notes", _("Notes"), "staffwork/staff/notes_panel.html", notes, order=5))
    register_organization_panel(MemberPanel("tasks", _("Tasks"), "staffwork/staff/tasks_panel.html", tasks, order=6))
