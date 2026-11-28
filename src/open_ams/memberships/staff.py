# SPDX-License-Identifier: AGPL-3.0-or-later
"""The memberships panel on the member page (D-0025): the person's memberships, here and elsewhere, with their
terms and the renewal-due mark."""

from typing import Any

from django.db.models import Prefetch
from django.http import HttpRequest
from django.utils.translation import gettext_lazy as _

from open_ams.memberships.models import Membership, MembershipTerm, association_today, in_grace, status_labels
from open_ams.people.staff import MemberPanel, register_member_panel
from open_ams.permissions import can, can_see, scoped, staff


def memberships(request: HttpRequest, person: Any) -> dict[str, Any] | None:
    subject = staff(request.user)
    if not (can_see(subject, "memberships", "type") and can_see(subject, "memberships", "status")):
        return None
    show_terms = can_see(subject, "membership_terms", "start_date") and can_see(subject, "membership_terms", "end_date")
    terms = scoped(subject, "membership_terms", MembershipTerm.objects.order_by("-start_date"))
    rows = scoped(
        subject,
        "memberships",
        Membership.objects.filter(person=person)
        .select_related("type", "association")
        .prefetch_related(Prefetch("terms", queryset=terms if show_terms else terms.none())),
    ).order_by("ended_on", "-joined_on", "pk")
    today = association_today()
    labels = status_labels()
    show_association = can_see(subject, "memberships", "association.name")
    found = []
    for row in rows:
        row_terms = list(row.terms.all())
        latest = row_terms[0] if row_terms else None
        found.append(
            {
                "membership": row,
                "status": labels[row.status],
                "association": row.association.name if show_association else "",
                "terms": row_terms,
                "latest": latest,
                "renewal_due": latest is not None and in_grace(row, latest.end_date, today),
            }
        )
    can_move = can(subject, "memberships.move_membership")
    return {"rows": found, "show_terms": show_terms, "show_association": show_association, "can_move": can_move}


def register() -> None:
    register_member_panel(
        MemberPanel("memberships", _("Memberships"), "memberships/staff/member_panel.html", memberships, order=5)
    )
