# SPDX-License-Identifier: AGPL-3.0-or-later
"""The memberships panel on the member page (D-0025) and the organization page (#182): the holder's memberships, here
and elsewhere, with their terms and the renewal-due mark, and links to add a membership or a term, to renew and to
correct a term (``staff_edit``)."""

from typing import Any

from django.db.models import Prefetch
from django.http import HttpRequest
from django.urls import reverse
from django.utils.translation import gettext_lazy as _

from open_ams.memberships.edit import NOT_ADMITTED, RENEWABLE
from open_ams.memberships.models import Membership, MembershipTerm, association_today, in_grace, status_labels
from open_ams.people.models import Person
from open_ams.people.staff import MemberPanel, register_member_panel, register_organization_panel
from open_ams.permissions import can, can_see, scoped, staff


def memberships(request: HttpRequest, holder: Any) -> dict[str, Any] | None:
    subject = staff(request.user)
    if not (can_see(subject, "memberships", "type") and can_see(subject, "memberships", "status")):
        return None
    show_terms = can_see(subject, "membership_terms", "start_date") and can_see(subject, "membership_terms", "end_date")
    terms = scoped(subject, "membership_terms", MembershipTerm.objects.order_by("-start_date"))
    rows = scoped(
        subject,
        "memberships",
        Membership.objects.filter(**{"person" if isinstance(holder, Person) else "organization": holder})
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
    add_term = can(subject, "memberships.add_membershipterm")
    edit_term = show_terms and can(subject, "memberships.change_membershipterm")
    for row in found:
        admitted = row["membership"].status not in NOT_ADMITTED
        pk = row["membership"].pk
        row["add_term_url"] = reverse("open_ams_memberships:term_add", args=[pk]) if add_term and admitted else ""
        renewable = row["membership"].status in RENEWABLE and row["latest"] is not None
        row["renew_url"] = reverse("open_ams_memberships:renew", args=[pk]) if add_term and renewable else ""
    add_url = ""
    if can(subject, "memberships.add_membership") and add_term:
        name = "add_for_person" if isinstance(holder, Person) else "add_for_organization"
        add_url = reverse(f"open_ams_memberships:{name}", args=[holder.pk])
    start_url = ""
    if isinstance(holder, Person) and can(subject, "memberships.add_application"):
        start_url = reverse("open_ams_memberships:application_type", args=[holder.pk])
    return {
        "start_url": start_url,
        "rows": found,
        "show_terms": show_terms,
        "show_association": show_association,
        "can_move": can_move,
        "edit_term": edit_term,
        "add_url": add_url,
    }


def register() -> None:
    panel = MemberPanel("memberships", _("Memberships"), "memberships/staff/member_panel.html", memberships, order=5)
    register_member_panel(panel)
    register_organization_panel(panel)
