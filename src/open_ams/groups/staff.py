# SPDX-License-Identifier: AGPL-3.0-or-later
"""The groups panel on the member page (D-0025): the person's current and past terms."""

from typing import Any

from django.http import HttpRequest
from django.utils.translation import gettext_lazy as _

from open_ams.groups.models import GroupMembership, association_today
from open_ams.people.staff import MemberPanel, register_member_panel
from open_ams.permissions import can_see, scoped, staff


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
    current, past = [], []
    for row in rows:
        ended = row.end_date is not None and row.end_date < today
        (past if ended else current).append(row)
    return {"current": current, "past": past}


def register() -> None:
    register_member_panel(MemberPanel("groups", _("Groups"), "groups/staff/member_panel.html", terms, order=10))
