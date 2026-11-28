# SPDX-License-Identifier: AGPL-3.0-or-later
"""The registries of the documents module (D-0025, D-0169): document kinds and good-standing checks.

A **kind** says what documents a person may get on a day (``offers``): one ``Offer`` per document, each with a key
that is stable for that person (``""`` for a letter about the person, ``"membership:<uuid>"`` for a certificate of
one membership...), the title printed on it and the data its template reads. ``explain`` may say why a person gets
none (shown to the member and to staff). Only ``current`` offers go into batches.

A **good-standing check** returns ``None`` when the person passes it on the day, or the reason they do not (a short
sentence without personal data, shown to the member). A person is in good standing when every check passes.
"""

import datetime
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from django.utils.functional import Promise


@dataclass(frozen=True)
class Offer:
    key: str
    title: str
    data: dict[str, Any] = field(default_factory=dict)
    current: bool = True


@dataclass(frozen=True)
class DocumentKind:
    key: str
    label: str | Promise
    template: str
    offers: Callable[[Any, datetime.date], list[Offer]]
    order: int = 100
    description: str | Promise = ""
    explain: Callable[[Any, datetime.date], list[str]] | None = None


@dataclass(frozen=True)
class StandingCheck:
    key: str
    label: str | Promise
    check: Callable[[Any, datetime.date], str | None]


_KINDS: dict[str, DocumentKind] = {}
_CHECKS: dict[str, StandingCheck] = {}


def register_kind(kind: DocumentKind, *, replace: bool = False) -> None:
    if kind.key in _KINDS and not replace:
        raise ValueError(f"document kind {kind.key!r} is registered twice; pass replace=True")
    _KINDS[kind.key] = kind


def kinds() -> list[DocumentKind]:
    return sorted(_KINDS.values(), key=lambda k: (k.order, k.key))


def get_kind(key: str) -> DocumentKind | None:
    return _KINDS.get(key)


def kind_choices() -> list[tuple[str, Any]]:
    return [(k.key, k.label) for k in kinds()]


def register_standing_check(check: StandingCheck, *, replace: bool = False) -> None:
    if check.key in _CHECKS and not replace:
        raise ValueError(f"good-standing check {check.key!r} is registered twice; pass replace=True")
    _CHECKS[check.key] = check


def standing_checks() -> list[StandingCheck]:
    return list(_CHECKS.values())


def standing_reasons(person: Any, on: datetime.date) -> list[str]:
    """Why ``person`` is not in good standing on ``on``: empty when they are."""
    return [str(reason) for c in _CHECKS.values() if (reason := c.check(person, on))]


def in_good_standing(person: Any, on: datetime.date) -> bool:
    return bool(_CHECKS) and not standing_reasons(person, on)
