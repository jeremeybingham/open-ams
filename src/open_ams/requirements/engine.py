# SPDX-License-Identifier: AGPL-3.0-or-later
"""The requirement engine (D-0039, D-0167): who a rule applies to, its cycles, and the stored status per person, rule
and cycle.

- **Who:** a rule applies to a person holding one of its membership types with this association in an active,
  provisional or suspended membership. Their join date for the rule is the earliest join date of those memberships.
- **Cycles:** fixed periods of ``cycle_months`` from ``cycle_starts_on``; rolling from the join date; or rolling from
  the last completion (the next cycle starts on the day the last one was met, and an unmet cycle stays the current
  one until it is met). The deadline is the cycle's last day.
- **New-member window:** when a rule has ``new_member_days``, a person who joins during a cycle has until the join
  date plus those days, counting evidence from the cycle's start. When the window runs into the next cycle, what was
  done in it also counts for that cycle (``window_counts_for_next_cycle``), or else that cycle counts only from the
  day after the window.
- **Status:** met (the rule type says so), else exempt (an exemption covers today or the deadline, or the person
  holds an exempt type), else due (deadline not passed) or overdue. Evidence completed after the deadline still
  counts for an overdue cycle, so late evidence clears it.
- **Recalculation:** a person's statuses are worked out again in the same transaction whenever their evidence,
  credentials, memberships or exemptions change (``signals.py``), all of a rule's when the rule changes (a job), and
  every person's once a night. When a rule stops applying to a person, their due and overdue rows go; met and exempt
  rows stay as the record.

Log lines carry ids and counts only (D-0099).
"""

import datetime
import logging
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field

from django.db.models import Min

from open_ams.memberships.models import Membership, Status, association_today
from open_ams.memberships.terms import add_months
from open_ams.people.federation import this_association
from open_ams.people.models import Organization
from open_ams.requirements.models import (
    CycleKind,
    RequirementExemption,
    RequirementRule,
    RequirementState,
    RequirementStatus,
)
from open_ams.requirements.rules import Window

log = logging.getLogger(__name__)
ONE_DAY = datetime.timedelta(days=1)
# Membership states in which a person must keep meeting the association's requirements.
SUBJECT = (Status.ACTIVE, Status.PROVISIONAL, Status.SUSPENDED)
OPEN = (RequirementState.DUE, RequirementState.OVERDUE)


def _months_from(anchor: datetime.date, on: datetime.date) -> int:
    """Whole months from ``anchor`` to ``on`` (negative before it)."""
    months = (on.year - anchor.year) * 12 + on.month - anchor.month
    return months - 1 if on.day < anchor.day else months


def _period(anchor: datetime.date, months: int, on: datetime.date) -> tuple[datetime.date, datetime.date]:
    n = _months_from(anchor, on) // months
    start = add_months(anchor, n * months)
    end = add_months(anchor, (n + 1) * months) - ONE_DAY
    if start > on:  # a short month moved the anchor's day: step back one period
        start, end = add_months(anchor, (n - 1) * months), start - ONE_DAY
    elif end < on:
        start, end = end + ONE_DAY, add_months(anchor, (n + 2) * months) - ONE_DAY
    return start, end


def cycle_for(
    rule: RequirementRule, joined: datetime.date, on: datetime.date, latest: RequirementStatus | None = None
) -> tuple[datetime.date, datetime.date]:
    """The cycle of ``rule`` that is current on ``on`` for a person who joined on ``joined``; ``latest`` is their
    latest stored row for the rule (rolling-from-completion cycles follow on from it)."""
    months = rule.cycle_months
    if rule.cycle_kind == CycleKind.FIXED:
        return _period(rule.cycle_starts_on, months, on)
    if rule.cycle_kind == CycleKind.FROM_JOIN:
        return _period(joined, months, max(on, joined))
    if latest is None or latest.cycle_start < joined:  # first cycle, or they joined again since
        start = joined
    elif latest.state != RequirementState.MET or on <= latest.cycle_end:
        return latest.cycle_start, latest.cycle_end
    else:
        start = latest.met_on or latest.cycle_end + ONE_DAY
    end = add_months(start, months) - ONE_DAY
    while end < on:
        start, end = end + ONE_DAY, add_months(end + ONE_DAY, months) - ONE_DAY
    return start, end


@dataclass
class _Facts:
    """What the engine knows about one rule's people on one day, read once per rule."""

    joined: dict[int, datetime.date]
    exemptions: dict[int, list[tuple[datetime.date, datetime.date | None]]] = field(default_factory=dict)
    exempt_by_type: set[int] = field(default_factory=set)


def _facts(rule: RequirementRule, person_ids: Iterable[int] | None, association: Organization | None) -> _Facts:
    memberships = Membership.objects.filter(person__isnull=False, status__in=SUBJECT)
    memberships = memberships.none() if association is None else memberships.filter(association=association)
    exemptions = RequirementExemption.objects.filter(rule=rule)
    if person_ids is not None:
        memberships = memberships.filter(person__in=person_ids)
        exemptions = exemptions.filter(person__in=person_ids)
    joined = dict(
        memberships.filter(type__in=rule.membership_types.all())
        .values("person")
        .annotate(first=Min("joined_on"))
        .values_list("person", "first")
    )
    facts = _Facts(joined=joined)
    for person_id, starts, ends in exemptions.values_list("person", "starts_on", "ends_on"):
        facts.exemptions.setdefault(person_id, []).append((starts, ends))
    facts.exempt_by_type = set(
        memberships.filter(type__in=rule.exempt_types.all()).values_list("person", flat=True).distinct()
    )
    return facts


def _exempt(facts: _Facts, person_id: int, days: Iterable[datetime.date]) -> bool:
    if person_id in facts.exempt_by_type:
        return True
    return any(
        starts <= day and (ends is None or day <= ends)
        for starts, ends in facts.exemptions.get(person_id, ())
        for day in days
    )


def _evaluate(
    rule: RequirementRule,
    person_id: int,
    joined: datetime.date,
    start: datetime.date,
    end: datetime.date,
    on: datetime.date,
    facts: _Facts,
    stored: RequirementStatus | None,
) -> RequirementStatus:
    deadline, counts_from = end, start
    if rule.new_member_days is not None:
        window_end = joined + datetime.timedelta(days=rule.new_member_days)
        if start <= joined <= end:
            deadline = window_end
        elif joined < start <= window_end:
            counts_from = joined if rule.window_counts_for_next_cycle else window_end + ONE_DAY
    outcome = rule.kind.evaluate(person_id, rule, Window(counts_from, max(deadline, on), on))
    if outcome.met:
        state = RequirementState.MET
    elif _exempt(facts, person_id, (on, deadline)):
        state = RequirementState.EXEMPT
    else:
        state = RequirementState.DUE if on <= deadline else RequirementState.OVERDUE
    met_on = outcome.met_on
    if met_on and stored is not None and stored.state == RequirementState.MET and stored.met_on:
        met_on = min(met_on, stored.met_on)  # a credential is met "today" every day: keep the first day
    values = {"cycle_end": end, "deadline": deadline, "state": state, "met_on": met_on, "progress": outcome.progress}
    if stored is not None and all(getattr(stored, k) == v for k, v in values.items()):
        return stored
    row, _created = RequirementStatus.objects.update_or_create(
        person_id=person_id, rule=rule, cycle_start=start, defaults=values
    )
    return row


def _recalculate_rule(
    rule: RequirementRule,
    on: datetime.date,
    person_ids: Iterable[int] | None = None,
    association: Organization | None = None,
) -> dict[str, int]:
    rows = RequirementStatus.objects.filter(rule=rule)
    if person_ids is not None:
        person_ids = list(person_ids)
        rows = rows.filter(person__in=person_ids)
    if not rule.active or rule.kind is None:
        gone, _ = rows.filter(state__in=OPEN).delete()
        return {"people": 0, "removed": gone}
    facts = _facts(rule, person_ids, association or this_association())
    stored: dict[int, list[RequirementStatus]] = defaultdict(list)
    for row in rows.order_by("-cycle_start"):
        stored[row.person_id].append(row)
    removed, _ = rows.exclude(person__in=list(facts.joined)).filter(state__in=OPEN).delete()
    for person_id, joined in facts.joined.items():
        mine = stored.get(person_id, [])
        start, end = cycle_for(rule, joined, on, mine[0] if mine else None)
        by_start = {row.cycle_start: row for row in mine}
        _evaluate(rule, person_id, joined, start, end, on, facts, by_start.get(start))
        for row in mine:
            if row.state not in OPEN or row.cycle_start == start:
                continue
            if row.cycle_start > start or row.cycle_end < joined:  # left over from older rule settings
                row.delete()
                removed += 1
            else:
                _evaluate(rule, person_id, joined, row.cycle_start, row.cycle_end, on, facts, row)
    return {"people": len(facts.joined), "removed": removed}


def recalculate_person(person_id: int, on: datetime.date | None = None) -> None:
    """Work out one person's statuses again, for every rule."""
    on = on or association_today()
    for rule in RequirementRule.objects.all():
        _recalculate_rule(rule, on, [person_id])


def recalculate_rule(
    rule: RequirementRule, on: datetime.date | None = None, association: Organization | None = None
) -> dict[str, int]:
    """Work out every person's status for ``rule`` again (for ``association``: this install's when not given)."""
    counts = _recalculate_rule(rule, on or association_today(), association=association)
    log.info("requirement rule recalculated", extra={"fields": {"rule": rule.pk, **counts}})
    return counts


def recalculate_all(on: datetime.date | None = None, association: Organization | None = None) -> None:
    """The nightly run: every rule, every person (the demo passes its association; an install uses its own)."""
    on = on or association_today()
    for rule in RequirementRule.objects.all():
        recalculate_rule(rule, on, association)


def current_rows(rows) -> list[RequirementStatus]:
    """From a person's stored rows: the latest cycle of each active rule, and any earlier cycle still overdue (or
    due), latest first; for the member page and the portal."""
    rows = rows.filter(rule__active=True).select_related("rule").order_by("rule__order", "rule__label", "-cycle_start")
    shown, seen = [], set()
    for row in rows:
        if row.rule_id not in seen or row.state in OPEN:
            shown.append(row)
        seen.add(row.rule_id)
    return shown
