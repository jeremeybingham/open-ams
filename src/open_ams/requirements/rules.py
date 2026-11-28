# SPDX-License-Identifier: AGPL-3.0-or-later
"""Requirement rule types (D-0039, D-0167): what a rule measures. No rule language: each type is a function with
settings on the rule. The core registers four; a layer (or billing, for "paid") registers more from its
``AppConfig.ready``::

    from open_ams.requirements.rules import Outcome, RuleType, register_rule_type

    register_rule_type(RuleType("paid", _("Dues paid"), dues_paid, needs={}))

``evaluate(person, rule, window)`` gets the person, the ``RequirementRule`` (its settings: ``rule.hours``,
``rule.evidence_kinds``, ``rule.credential_type``, ``rule.region``, ``rule.valid_months``) and the ``Window`` to
count in, and returns an ``Outcome``: the day the requirement was met (``None`` when it is not) and, for a rule
that counts, how far along the person is. ``needs`` names the settings a rule of this type must have.
"""

import datetime
from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from django.db.models import Sum
from django.utils.functional import Promise
from django.utils.translation import gettext_lazy as _

SETTINGS = frozenset({"hours", "evidence_kinds", "credential_type", "region", "valid_months"})


@dataclass(frozen=True)
class Window:
    """What counts for one person, rule and cycle: evidence completed from ``start`` to ``end`` (both included);
    ``on`` is the day of the calculation (a credential must be valid on it)."""

    start: datetime.date
    end: datetime.date
    on: datetime.date


@dataclass(frozen=True)
class Outcome:
    met_on: datetime.date | None = None
    progress: Decimal | None = None

    @property
    def met(self) -> bool:
        return self.met_on is not None


@dataclass(frozen=True)
class RuleType:
    key: str
    label: str | Promise
    evaluate: Callable[[Any, Any, Window], Outcome]
    needs: frozenset[str] = frozenset()
    help_text: str | Promise = ""

    def __post_init__(self) -> None:
        object.__setattr__(self, "needs", frozenset(self.needs))
        if not self.needs <= SETTINGS:
            raise ValueError(f"rule type {self.key!r} needs unknown settings {sorted(self.needs - SETTINGS)}")


_TYPES: dict[str, RuleType] = {}


def register_rule_type(*items: RuleType) -> None:
    for item in items:
        if item.key in _TYPES:
            raise ValueError(f"rule type {item.key!r} is registered twice")
        _TYPES[item.key] = item


def rule_types() -> dict[str, RuleType]:
    return dict(_TYPES)


def rule_type_choices() -> list[tuple[str, Any]]:
    return [(key, item.label) for key, item in _TYPES.items()]


def _evidence(person: Any, rule: Any, window: Window):
    from open_ams.requirements.models import Evidence

    found = Evidence.objects.counted().filter(person=person, completed_on__range=(window.start, window.end))
    kinds = list(rule.evidence_kinds.all()) if rule.pk else []
    return found.filter(kind__in=kinds) if kinds else found


def credit_hours(person: Any, rule: Any, window: Window) -> Outcome:
    """Approved hours of the rule's evidence kinds (any kind when none is set) add up to ``rule.hours``; met on the
    day the total reached it."""
    total = Decimal(0)
    for completed_on, hours in (
        _evidence(person, rule, window).order_by("completed_on", "pk").values_list("completed_on", "hours")
    ):
        total += hours
        if total >= rule.hours:
            return Outcome(met_on=completed_on, progress=_whole(_evidence(person, rule, window)))
    return Outcome(progress=total)


def _whole(found) -> Decimal:
    return found.aggregate(total=Sum("hours"))["total"] or Decimal(0)


def course(person: Any, rule: Any, window: Window) -> Outcome:
    """Approved evidence of one of the rule's kinds (a named course) completed in the window; met on the first."""
    first = _evidence(person, rule, window).order_by("completed_on").values_list("completed_on", flat=True).first()
    return Outcome(met_on=first)


def credential(person: Any, rule: Any, window: Window) -> Outcome:
    """A credential of the rule's type (and region, when set) valid on the day of the calculation."""
    from open_ams.requirements.models import Credential

    found = Credential.objects.filter(person=person, type_id=rule.credential_type_id).valid(window.on)
    if rule.region:
        found = found.filter(region__iexact=rule.region)
    return Outcome(met_on=window.on if found.exists() else None)


def document(person: Any, rule: Any, window: Window) -> Outcome:
    """Approved evidence of one of the rule's kinds, with a file, dated no more than ``rule.valid_months`` before the
    day of the calculation (and within the window); met on the date of the latest."""
    from open_ams.memberships.terms import add_months

    oldest = max(window.start, add_months(window.on, -rule.valid_months) + datetime.timedelta(days=1))
    found = _evidence(person, rule, window).filter(completed_on__gte=oldest).exclude(file="")
    latest = found.order_by("-completed_on").values_list("completed_on", flat=True).first()
    return Outcome(met_on=latest)


register_rule_type(
    RuleType(
        "credit_hours", _("Credit hours in a cycle"), credit_hours, needs={"hours"},
        help_text=_("Approved hours of the chosen evidence kinds (all kinds when none is chosen) reach the number."),
    ),
    RuleType(
        "course", _("A named course in a cycle"), course, needs={"evidence_kinds"},
        help_text=_("Approved evidence of one of the chosen kinds, completed in the cycle."),
    ),
    RuleType(
        "credential", _("A valid credential"), credential, needs={"credential_type"},
        help_text=_("A credential of the type (and region, when given) that is valid today."),
    ),
    RuleType(
        "document", _("A document on file"), document, needs={"evidence_kinds", "valid_months"},
        help_text=_("Approved evidence of one of the chosen kinds with its file, no older than the months given."),
    ),
)  # fmt: skip
