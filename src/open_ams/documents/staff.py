# SPDX-License-Identifier: AGPL-3.0-or-later
"""The documents panel on the member page (D-0169): the person's documents, newest first, and the documents staff
may issue to them today (or why the person gets none, for good standing)."""

from typing import Any

from django.http import HttpRequest
from django.utils.translation import gettext_lazy as _

from open_ams.documents import registry
from open_ams.documents.models import Document
from open_ams.memberships.models import association_today
from open_ams.people.staff import MemberPanel, register_member_panel
from open_ams.permissions import can, scoped, staff


def documents(request: HttpRequest, person: Any) -> dict[str, Any] | None:
    subject = staff(request.user)
    if not can(subject, "documents.view_document"):
        return None
    rows = scoped(subject, "documents", Document.objects.filter(person=person)).order_by("-issued_on", "-pk")
    available = []
    if can(subject, "documents.add_document"):
        today = association_today()
        for kind in registry.kinds():
            offers = kind.offers(person, today)
            reasons = kind.explain(person, today) if kind.explain and not offers else []
            available.append({"kind": kind, "offers": offers, "reasons": reasons})
    return {"rows": list(rows[:50]), "available": available}


def register() -> None:
    register_member_panel(
        MemberPanel(
            "documents", _("Letters and certificates"), "documents/staff/member_panel.html", documents, order=10
        )
    )
