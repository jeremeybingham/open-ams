# SPDX-License-Identifier: AGPL-3.0-or-later
"""The credentials and evidence panels on the member page (D-0025, D-0165, D-0166): the person's credentials, valid
ones first, and their evidence, newest first with the approved hours, each with links to add and to open."""

from typing import Any

from django.db.models import Sum
from django.http import HttpRequest
from django.utils.translation import gettext_lazy as _

from open_ams.people.staff import MemberPanel, register_member_panel
from open_ams.permissions import can, can_see, scoped, staff
from open_ams.requirements.models import Credential, Evidence, EvidenceStatus, association_today


def credentials(request: HttpRequest, person: Any) -> dict[str, Any] | None:
    subject = staff(request.user)
    if not (can_see(subject, "credentials", "type") and can_see(subject, "credentials", "status")):
        return None
    rows = scoped(
        subject, "credentials", Credential.objects.filter(person=person).select_related("type", "issuer")
    ).order_by("type__order", "type__label", "-expires_on", "pk")
    today = association_today()
    found = [{"credential": c, "valid": c.is_valid(today), "expired": c.is_expired(today)} for c in rows]
    found.sort(key=lambda row: not row["valid"])
    return {
        "rows": found,
        "show_number": can_see(subject, "credentials", "number"),
        "can_add": can(subject, "requirements.add_credential"),
        "can_change": can(subject, "requirements.change_credential"),
    }


def evidence(request: HttpRequest, person: Any) -> dict[str, Any] | None:
    subject = staff(request.user)
    if not all(can_see(subject, "evidence", f) for f in ("kind", "title", "hours", "completed_on", "status")):
        return None
    rows = scoped(subject, "evidence", Evidence.objects.filter(person=person).select_related("kind"))
    rows = rows.order_by("-completed_on", "-pk")
    approved = rows.filter(status=EvidenceStatus.APPROVED).aggregate(total=Sum("hours"))["total"] or 0
    return {
        "rows": list(rows),
        "approved_hours": approved,
        "can_add": can(subject, "requirements.add_evidence"),
        "can_open": can(subject, "requirements.change_evidence") or can(subject, "requirements.decide_evidence"),
    }


def register() -> None:
    register_member_panel(
        MemberPanel("credentials", _("Credentials"), "requirements/staff/member_panel.html", credentials, order=8)
    )
    register_member_panel(
        MemberPanel("evidence", _("Evidence"), "requirements/staff/evidence_panel.html", evidence, order=9)
    )
