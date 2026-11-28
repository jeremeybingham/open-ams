# SPDX-License-Identifier: AGPL-3.0-or-later
"""The memberships module's extension points (D-0025, D-0034, D-0035, D-0036): eligibility checks, benefit flags,
membership types a layer installs, membership validators and a layer's own status codes.

A layer registers from its ``AppConfig.ready``::

    from open_ams.memberships.registry import (
        BenefitFlag, EligibilityCheck, TypeSpec, register_benefit, register_check, register_type, register_validator,
    )

    register_check(EligibilityCheck("license", _("Holds a real estate license"), has_license, uses={"code"}))
    register_benefit(BenefitFlag("mls_access", _("MLS access")))
    register_type(TypeSpec("realtor", "REALTOR®", checks=(("license", {}),), benefits=("portal", "voting")))
    register_validator(only_one_primary)  # called from Membership.clean(); raises ValidationError
    register_status_codes(StatusCodes("m1", _("NAR M1"), {"A": ("active",), "P": ("provisional",),
                                                          "I": ("suspended", "lapsed", "terminated", ...)}))
    register_application_check(ApplicationCheck("nrds", _("No NRDS record already"), no_existing_nrds_id))

A check gets the holder (a ``Person`` or an ``Organization``), the type's check row (``rule.number``,
``rule.other_type``, ``rule.code`` carry its settings; ``uses`` names the ones it needs) and the date, and returns
``None`` when the holder passes or a short reason when not. It never puts personal values (a birth date) in the
reason.

An application check (D-0038) gets the ``Application`` and returns ``None`` when it passes or a short reason (no
personal values) when not. It runs on submission and again before approval, on every type, after the type's own
eligibility checks; a failed check is shown to staff and rejects nothing on its own.

Status codes map a layer's own codes onto the core states (D-0036): each core state has at most one code in a system,
a code may stand for several states. ``status_code(system, status)`` and ``statuses_for(system, code)`` translate; the
core never stores the layer's codes. To act on a move, a layer connects to
``open_ams.memberships.signals.status_changed``.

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
class ApplicationCheck:
    key: str
    label: str | Promise
    run: Callable[[Any], str | Promise | None]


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


@dataclass(frozen=True)
class StatusCodes:
    """A layer's status codes: ``codes`` maps each of its codes to the core states it stands for."""

    system: str
    label: str | Promise
    codes: dict[str, tuple[str, ...]]

    def __post_init__(self) -> None:
        seen: dict[str, str] = {}
        for code, states in self.codes.items():
            for state in states:
                if state in seen:
                    raise ValueError(
                        f"status codes {self.system!r}: state {state!r} has codes {seen[state]!r} and {code!r}"
                    )
                seen[state] = code


_STATUS_CODES: dict[str, StatusCodes] = {}
_CHECKS: dict[str, EligibilityCheck] = {}
_BENEFITS: dict[str, BenefitFlag] = {}
_TYPES: dict[str, TypeSpec] = {}
_VALIDATORS: list[Callable[[Any], None]] = []
_APPLICATION_CHECKS: dict[str, ApplicationCheck] = {}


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


def register_application_check(*items: ApplicationCheck) -> None:
    for item in items:
        _add(_APPLICATION_CHECKS, item.key, item, "application check")


def application_checks() -> dict[str, ApplicationCheck]:
    return dict(_APPLICATION_CHECKS)


def register_validator(validator: Callable[[Any], None]) -> None:
    _VALIDATORS.append(validator)


def register_status_codes(*items: StatusCodes) -> None:
    from open_ams.memberships.models import Status

    for item in items:
        unknown = {state for states in item.codes.values() for state in states} - set(Status.values)
        if unknown:
            raise ValueError(f"status codes {item.system!r} name unknown states {sorted(unknown)}")
        _add(_STATUS_CODES, item.system, item, "status codes")


def status_codes() -> dict[str, StatusCodes]:
    return dict(_STATUS_CODES)


def status_code(system: str, status: str) -> str | None:
    """The layer code for a core state, or ``None`` when the system has none for it."""
    for code, states in _STATUS_CODES[system].codes.items():
        if status in states:
            return code
    return None


def statuses_for(system: str, code: str) -> tuple[str, ...]:
    """The core states a layer code stands for (empty for an unknown code)."""
    return _STATUS_CODES[system].codes.get(code, ())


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


def unregister(
    *,
    checks: Iterable[str] = (),
    benefits: Iterable[str] = (),
    types: Iterable[str] = (),
    status_codes: Iterable[str] = (),
    application_checks: Iterable[str] = (),
) -> None:
    """Remove registrations (for tests)."""
    for key in application_checks:
        _APPLICATION_CHECKS.pop(key, None)
    for key in status_codes:
        _STATUS_CODES.pop(key, None)
    for key in checks:
        _CHECKS.pop(key, None)
    for key in benefits:
        _BENEFITS.pop(key, None)
    for key in types:
        _TYPES.pop(key, None)
