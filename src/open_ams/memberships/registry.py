# SPDX-License-Identifier: AGPL-3.0-or-later
"""The memberships module's extension points (D-0025, D-0034, D-0035): eligibility checks, benefit flags, membership
types a layer installs, and membership validators.

A layer registers from its ``AppConfig.ready``::

    from open_ams.memberships.registry import (
        BenefitFlag, EligibilityCheck, TypeSpec, register_benefit, register_check, register_type, register_validator,
    )

    register_check(EligibilityCheck("license", _("Holds a real estate license"), has_license, uses={"code"}))
    register_benefit(BenefitFlag("mls_access", _("MLS access")))
    register_type(TypeSpec("realtor", "REALTOR®", checks=(("license", {}),), benefits=("portal", "voting")))
    register_validator(only_one_primary)  # called from Membership.clean(); raises ValidationError

A check gets the holder (a ``Person`` or an ``Organization``), the type's check row (``rule.number``,
``rule.other_type``, ``rule.code`` carry its settings; ``uses`` names the ones it needs) and the date, and returns
``None`` when the holder passes or a short reason when not. It never puts personal values (a birth date) in the
reason.

Types a layer registers are created by ``migrate`` when no type has their code; after that they are data, and staff
changes to them are kept (D-0034).
"""

import datetime
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from typing import Any

from django.utils.functional import Promise

PARAMETERS = frozenset({"number", "other_type", "code"})


@dataclass(frozen=True)
class EligibilityCheck:
    key: str
    label: str | Promise
    run: Callable[[Any, Any, datetime.date], str | Promise | None]
    uses: frozenset[str] = frozenset()
    help_text: str | Promise = ""

    def __post_init__(self) -> None:
        object.__setattr__(self, "uses", frozenset(self.uses))
        if not self.uses <= PARAMETERS:
            raise ValueError(f"eligibility check {self.key!r} uses unknown settings {sorted(self.uses - PARAMETERS)}")


@dataclass(frozen=True)
class BenefitFlag:
    key: str
    label: str | Promise


@dataclass(frozen=True)
class TypeSpec:
    """A membership type a layer installs. ``checks`` are ``(check key, {"number": ..., "other_type": code,
    "code": ...})`` pairs."""

    code: str
    label: str | Promise
    holder_kind: str = "person"
    term_rule: str = "calendar"
    term_months: int = 12
    renewal_month: int = 1
    renewal_day: int = 1
    grace_days: int = 30
    description: str | Promise = ""
    benefits: tuple[str, ...] = ()
    checks: tuple[tuple[str, dict[str, Any]], ...] = field(default=())


_CHECKS: dict[str, EligibilityCheck] = {}
_BENEFITS: dict[str, BenefitFlag] = {}
_TYPES: dict[str, TypeSpec] = {}
_VALIDATORS: list[Callable[[Any], None]] = []


def _add(registry: dict, key: str, item: Any, what: str) -> None:
    if key in registry:
        raise ValueError(f"{what} {key!r} is registered twice")
    registry[key] = item


def register_check(*items: EligibilityCheck) -> None:
    for item in items:
        _add(_CHECKS, item.key, item, "eligibility check")


def register_benefit(*items: BenefitFlag) -> None:
    for item in items:
        _add(_BENEFITS, item.key, item, "benefit flag")


def register_type(*items: TypeSpec) -> None:
    for item in items:
        _add(_TYPES, item.code, item, "membership type")


def register_validator(validator: Callable[[Any], None]) -> None:
    _VALIDATORS.append(validator)


def checks() -> dict[str, EligibilityCheck]:
    return dict(_CHECKS)


def benefits() -> dict[str, BenefitFlag]:
    return dict(_BENEFITS)


def types() -> dict[str, TypeSpec]:
    return dict(_TYPES)


def validators() -> list[Callable[[Any], None]]:
    return list(_VALIDATORS)


def check_choices() -> list[tuple[str, Any]]:
    return [(c.key, c.label) for c in _CHECKS.values()]


def benefit_choices() -> list[tuple[str, Any]]:
    return [(b.key, b.label) for b in _BENEFITS.values()]


def unregister(*, checks: Iterable[str] = (), benefits: Iterable[str] = (), types: Iterable[str] = ()) -> None:
    """Remove registrations (for tests)."""
    for key in checks:
        _CHECKS.pop(key, None)
    for key in benefits:
        _BENEFITS.pop(key, None)
    for key in types:
        _TYPES.pop(key, None)
