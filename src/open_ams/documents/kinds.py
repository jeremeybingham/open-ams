# SPDX-License-Identifier: AGPL-3.0-or-later
"""The core's document kinds and good-standing checks (D-0043, D-0169).

Good standing (v0.2): an active membership with this association, and no overdue requirement. Billing adds "no
overdue balance" in v0.3; layers add their own checks.

- **Letter of good standing**: offered to a person in good standing; ``explain`` gives the reasons otherwise.
- **Membership certificate**: one per active membership the person holds with this association.
- **Requirement completion certificate**: one per requirement cycle the person met; the latest met cycle of each
  rule is the current one (batches issue only those).
"""

import datetime
from typing import Any

from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from open_ams.documents.registry import (
    DocumentKind,
    Offer,
    StandingCheck,
    register_kind,
    register_standing_check,
    standing_reasons,
)
from open_ams.memberships.models import Membership, Status
from open_ams.people.federation import this_association
from open_ams.requirements.models import RequirementState, RequirementStatus


def _active_memberships(person: Any) -> Any:
    association = this_association()
    if association is None:
        return Membership.objects.none()
    return (
        Membership.objects.filter(person=person, association=association, status=Status.ACTIVE)
        .select_related("type")
        .order_by("type__order", "type__label", "pk")
    )


def _active_membership(person: Any, on: datetime.date) -> str | None:
    if _active_memberships(person).exists():
        return None
    return _("There is no active membership with the association.")


def _no_overdue_requirement(person: Any, on: datetime.date) -> str | None:
    if RequirementStatus.objects.filter(person=person, state=RequirementState.OVERDUE).exists():
        return _("A requirement is overdue.")
    return None


register_standing_check(StandingCheck("active_membership", gettext_lazy("Active membership"), _active_membership))
register_standing_check(
    StandingCheck("no_overdue_requirement", gettext_lazy("No overdue requirement"), _no_overdue_requirement)
)


def _good_standing(person: Any, on: datetime.date) -> list[Offer]:
    if standing_reasons(person, on):
        return []
    memberships = [{"type": m.type.label, "joined_on": m.joined_on} for m in _active_memberships(person)]
    data = {"memberships": memberships, "member_number": person.member_number}
    return [Offer("", _("Letter of good standing"), data)]


def _membership_certificates(person: Any, on: datetime.date) -> list[Offer]:
    return [
        Offer(
            f"membership:{m.uuid}",
            _("Certificate of membership: %(type)s") % {"type": m.type.label},
            {"type": m.type.label, "joined_on": m.joined_on, "member_number": person.member_number},
        )
        for m in _active_memberships(person)
    ]


def _requirement_certificates(person: Any, on: datetime.date) -> list[Offer]:
    rows = (
        RequirementStatus.objects.filter(person=person, state=RequirementState.MET)
        .select_related("rule")
        .order_by("rule__order", "rule__label", "-cycle_start")
    )
    offers, seen = [], set()
    for row in rows:
        offers.append(
            Offer(
                f"requirement:{row.pk}",
                _("Certificate of completion: %(rule)s") % {"rule": row.rule.label},
                {
                    "rule": row.rule.label, "cycle_start": row.cycle_start, "cycle_end": row.cycle_end,
                    "met_on": row.met_on, "hours": row.progress if row.rule.hours else None,
                },
                current=row.rule_id not in seen,
            )
        )  # fmt: skip
        seen.add(row.rule_id)
    return offers


register_kind(
    DocumentKind(
        "good_standing", gettext_lazy("Letter of good standing"), "documents/pdf/good_standing.html", _good_standing,
        order=10, description=gettext_lazy("Confirms that you are a member in good standing today."),
        explain=standing_reasons,
    )
)  # fmt: skip
register_kind(
    DocumentKind(
        "membership_certificate", gettext_lazy("Membership certificate"),
        "documents/pdf/membership_certificate.html", _membership_certificates, order=20,
        description=gettext_lazy("A certificate of each membership you hold."),
    )
)  # fmt: skip
register_kind(
    DocumentKind(
        "requirement_certificate", gettext_lazy("Requirement completion certificate"),
        "documents/pdf/requirement_certificate.html", _requirement_certificates, order=30,
        description=gettext_lazy("A certificate for each requirement you completed."),
    )
)  # fmt: skip
