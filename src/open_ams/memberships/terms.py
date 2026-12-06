# SPDX-License-Identifier: AGPL-3.0-or-later
"""Term dates, eligibility and granting a term (D-0034, D-0037).

Calendar terms end on the day before a renewal date: the type's renewal day and month, then every ``term_months``
after it. A first term runs from the join date to the next of those, so it may be short (proration is billing's, in
v0.3). Anniversary terms run ``term_months`` from their start, the first one from the join date. A renewal starts
the day after the latest term ends.
"""

import calendar
import datetime

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils.translation import gettext_lazy as _

from open_ams.memberships import registry
from open_ams.memberships.models import Membership, MembershipTerm, MembershipType, TermRule, association_today
from open_ams.people.models import Organization, Person

ONE_DAY = datetime.timedelta(days=1)


class NotEligible(ValidationError):
    """The holder fails one or more of the type's eligibility checks; ``reasons`` lists them."""

    def __init__(self, reasons: list[str]) -> None:
        super().__init__(reasons)
        self.reasons = reasons


def add_months(day: datetime.date, months: int) -> datetime.date:
    """``day`` moved by ``months``; a day past the end of the new month becomes its last day (31 Jan + 1 = 28 Feb)."""
    month = day.month - 1 + months
    year, month = day.year + month // 12, month % 12 + 1
    return day.replace(year=year, month=month, day=min(day.day, calendar.monthrange(year, month)[1]))


def term_end(membership_type: MembershipType, start: datetime.date) -> datetime.date:
    """The last day of a term of ``membership_type`` that starts on ``start``."""
    months = membership_type.term_months
    if membership_type.term_rule == TermRule.ANNIVERSARY:
        return add_months(start, months) - ONE_DAY
    renewal = datetime.date(start.year, membership_type.renewal_month, membership_type.renewal_day)
    if renewal > start:
        renewal = renewal.replace(year=start.year - 1)
    boundary = add_months(renewal, months)
    while boundary <= start:
        boundary = add_months(boundary, months)
    return boundary - ONE_DAY


def next_term_dates(membership: Membership) -> tuple[datetime.date, datetime.date]:
    """The dates of the membership's next term: from the join date, or from the day after its latest term."""
    latest = membership.latest_term()
    start = latest.end_date + ONE_DAY if latest else membership.joined_on
    return start, term_end(membership.type, start)


def eligibility(
    membership_type: MembershipType, holder: Person | Organization, on: datetime.date | None = None
) -> list[str]:
    """Why ``holder`` may not hold ``membership_type`` on ``on``: an empty list when it may."""
    on = on or association_today()
    reasons: list[str] = []
    if not membership_type.holds(holder):
        reasons.append(str(_("This membership type cannot be held by this kind of holder.")))
    found = registry.checks()
    for rule in membership_type.eligibility_checks.select_related("other_type"):
        check = found.get(rule.check_key)
        if check is None:
            reasons.append(str(_("The check %(check)s is no longer available.") % {"check": rule.check_key}))
        elif (reason := check.run(holder, rule, on)) is not None:
            reasons.append(str(reason))
    return reasons


def grant_term(
    membership: Membership,
    granted: str,
    *,
    start: datetime.date | None = None,
    end: datetime.date | None = None,
    check: bool = True,
    on: datetime.date | None = None,
    note: str = "",
) -> MembershipTerm:
    """Add the membership's next term (or one from ``start``, to ``end`` when given) and return it.

    A join or renewal runs the type's eligibility checks first (``check=False`` skips them, for imports and staff
    corrections) and raises ``NotEligible`` with the reasons. A term that overlaps another raises ``ValidationError``.
    """
    with transaction.atomic():
        membership = Membership.objects.select_for_update().select_related("type").get(pk=membership.pk)
        checked = check and granted in (MembershipTerm.Granted.JOIN, MembershipTerm.Granted.RENEWAL)
        if checked and (reasons := eligibility(membership.type, membership.holder, on)):
            raise NotEligible(reasons)
        if start is None:
            start, rule_end = next_term_dates(membership)
        else:
            rule_end = term_end(membership.type, start)
        term = MembershipTerm(
            membership=membership, start_date=start, end_date=end or rule_end, granted=granted, note=note
        )
        term.full_clean()
        term.save()
    return term
