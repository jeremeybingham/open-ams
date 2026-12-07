# SPDX-License-Identifier: AGPL-3.0-or-later
"""The groups panel on the member page (D-0025): the person's current and past terms, with links to add them to a
group, correct a term or end it (#186)."""

from typing import Any

from django.http import HttpRequest
from django.urls import reverse
from django.utils.http import urlencode
from django.utils.translation import gettext_lazy as _

from open_ams.groups.models import GroupMembership, association_today
from open_ams.people.staff import MemberPanel, register_member_panel
from open_ams.permissions import can, can_see, scoped, staff


def terms(request: HttpRequest, person: Any) -> dict[str, Any] | None:
    subject = staff(request.user)
    if not (can_see(subject, "group_memberships", "position") and can_see(subject, "group_memberships", "group.name")):
        return None
    rows = scoped(
        subject,
        "group_memberships",
        GroupMembership.objects.filter(person=person).select_related("group", "position"),
    ).order_by("-start_date", "pk")
    today = association_today()
    back = urlencode({"next": reverse("open_ams_people:member", args=[person.pk])})
    change = can(subject, "groups.change_groupmembership")
    current, past = [], []
    for row in rows:
        ended = row.end_date is not None and row.end_date < today
        item = {
            "term": row,
            "group_url": reverse("open_ams_groups:group", args=[row.group_id])
            if can(subject, "groups.view_group")
            else "",
            "edit_url": f"{reverse('open_ams_groups:term_edit', args=[row.pk])}?{back}" if change else "",
            "end_url": f"{reverse('open_ams_groups:term_end', args=[row.pk])}?{back}" if change and not ended else "",
        }
        (past if ended else current).append(item)
    add_url = ""
    if can(subject, "groups.add_groupmembership") and can(subject, "groups.view_group"):
        add_url = f"{reverse('open_ams_groups:person_add', args=[person.pk])}?{back}"
    return {"current": current, "past": past, "add_url": add_url}


def register() -> None:
    register_member_panel(MemberPanel("groups", _("Groups"), "groups/staff/member_panel.html", terms, order=10))
