# SPDX-License-Identifier: AGPL-3.0-or-later
"""The core's eligibility checks and benefit flags (D-0034). The "holds a credential type" check is registered
by ``open_ams.requirements`` (D-0165); layers register their own (``registry.py``)."""

import datetime
from typing import Any

from django.utils.translation import gettext_lazy as _

from open_ams.memberships.registry import BenefitFlag, EligibilityCheck, register_benefit, register_check
from open_ams.people.models import Person


def _age(birth: datetime.date, on: datetime.date) -> int:
    return on.year - birth.year - ((on.month, on.day) < (birth.month, birth.day))


def minimum_age(holder: Any, rule: Any, on: datetime.date) -> Any:
    if not isinstance(holder, Person):
        return _("Only a person can pass an age check.")
    if holder.birth_date is None:
        return _("No birth date is on record for the age check.")
    if _age(holder.birth_date, on) < rule.number:
        return _("Younger than the minimum age of %(age)s.") % {"age": rule.number}
    return None


def maximum_age(holder: Any, rule: Any, on: datetime.date) -> Any:
    if not isinstance(holder, Person):
        return _("Only a person can pass an age check.")
    if holder.birth_date is None:
        return _("No birth date is on record for the age check.")
    if _age(holder.birth_date, on) > rule.number:
        return _("Older than the maximum age of %(age)s.") % {"age": rule.number}
    return None


def holds_type(holder: Any, rule: Any, on: datetime.date) -> Any:
    """Active or provisional and not ended on ``on``, with any association."""
    from django.db.models import Q

    from open_ams.memberships.models import HOLDING

    held = holder.memberships.filter(type=rule.other_type_id, status__in=HOLDING, joined_on__lte=on).filter(
        Q(ended_on__isnull=True) | Q(ended_on__gte=on)
    )
    if not held.exists():
        return _("Does not hold a %(type)s membership.") % {"type": rule.other_type}
    return None


register_check(
    EligibilityCheck(
        "minimum_age", _("At least an age"), minimum_age, uses={"number"},
        help_text=_("The person is at least this many years old (the number)."),
    ),
    EligibilityCheck(
        "maximum_age", _("At most an age"), maximum_age, uses={"number"},
        help_text=_("The person is at most this many years old (the number)."),
    ),
    EligibilityCheck(
        "holds_type", _("Holds another membership type"), holds_type, uses={"other_type"},
        help_text=_("The holder has an active or provisional membership of the other type, here or elsewhere."),
    ),
)  # fmt: skip

register_benefit(
    BenefitFlag("portal", _("Portal access")),
    BenefitFlag("directory", _("Listed in the member directory")),
    BenefitFlag("member_prices", _("Member prices")),
    BenefitFlag("voting", _("Voting rights")),
)
