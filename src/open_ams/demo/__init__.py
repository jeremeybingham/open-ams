# SPDX-License-Identifier: AGPL-3.0-or-later
"""The demo data generator (D-0103, D-0113, D-0137): an invented association of any size, for the demo site, the
staff-shell prototype and the load test.

Each module or layer adds its records in its ``demo.py`` (found at start-up), with a step that reads what earlier
steps made from ``demo.made`` and leaves its own there for later ones::

    from open_ams.demo import Demo, register

    @register("groups", fills=["groups.Group", "groups.GroupMembership"])
    def build(demo: Demo) -> None:
        members = demo.made["members"]
        ...
        demo.count("groups", len(groups))

Steps run in the order of ``INSTALLED_APPS`` (core modules from the bottom up, layers last), all in one transaction.
``fills`` names the models a step writes: ``build`` refuses a database where any of them has rows already, and the
tests check that every model of a module is covered (the definition of done, D-0113).

Everything is invented and the same seed gives the same data (apart from UUIDs and timestamps): names from built-in
word lists, email addresses at the reserved ``example.com``/``.org``/``.net`` domains (RFC 2606), phone numbers in
the fictional ``555-0100`` to ``555-0199`` range, addresses in invented towns.
"""

import datetime
import random
import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from typing import Any, TextIO

from django.apps import apps as django_apps
from django.db import transaction

from open_ams.demo.words import FAMILY_PREFIXES, FAMILY_SUFFIXES, GIVEN_NAMES, STREET_TYPES, STREETS, TOWNS
from open_ams.permissions import Subject, staff

Build = Callable[["Demo"], None]


@dataclass(frozen=True)
class Step:
    key: str
    build: Build
    fills: tuple[str, ...]


_STEPS: dict[str, Step] = {}


def register(key: str, *, fills: Iterable[str]) -> Callable[[Build], Build]:
    """Add a step that builds demo records; ``fills`` lists the models (``app_label.Model``) it writes."""

    def decorator(build: Build) -> Build:
        if key in _STEPS:
            raise ValueError(f"demo step {key!r} is registered twice")
        _STEPS[key] = Step(key, build, tuple(fills))
        return build

    return decorator


def steps() -> list[Step]:
    return list(_STEPS.values())


@dataclass
class Demo:
    """What a step gets: the size, a seeded random generator, the demo staff member, what earlier steps made and
    helpers for invented values."""

    members: int
    rng: random.Random
    today: datetime.date
    staff: Subject
    made: dict[str, Any] = field(default_factory=dict)
    counts: dict[str, int] = field(default_factory=dict)
    files: dict[str, Callable[[TextIO], None]] = field(default_factory=dict)
    _emails: int = 0
    _phones: int = 0

    def count(self, what: str, n: int) -> None:
        """Add ``n`` to the summary line ``what``."""
        self.counts[what] = self.counts.get(what, 0) + n

    def add_file(self, name: str, write: Callable[[TextIO], None]) -> None:
        """Offer an example file (``people.csv``); the command writes it when asked (``--files``)."""
        self.files[name] = write

    def chance(self, p: float) -> bool:
        return self.rng.random() < p

    def given_name(self) -> str:
        return self.rng.choice(GIVEN_NAMES)

    def family_name(self) -> str:
        return self.rng.choice(FAMILY_PREFIXES) + self.rng.choice(FAMILY_SUFFIXES)

    def date_between(self, start: datetime.date, end: datetime.date) -> datetime.date:
        return start + datetime.timedelta(days=self.rng.randint(0, max(0, (end - start).days)))

    def years_ago(self, years: float) -> datetime.date:
        return self.today - datetime.timedelta(days=round(years * 365.25))

    def email(self, *parts: str) -> str:
        """A unique address at a reserved domain, from name parts: ``ada.quill.17@example.org``."""
        self._emails += 1
        local = ".".join(p for p in (re.sub(r"[^a-z0-9]", "", part.lower()) for part in parts) if p) or "person"
        return f"{local}.{self._emails}@example.{self.rng.choice(('com', 'org', 'net'))}"

    def phone(self) -> str | None:
        """A unique fictional number, ``(2xx) 555-01xx``; ``None`` once the 79,900 of them are used."""
        n, self._phones = self._phones, self._phones + 1
        if n >= 799 * 100:
            return None
        return f"({201 + n // 100}) 555-01{n % 100:02d}"

    def address(self) -> dict[str, str]:
        """Address fields in an invented town."""
        street = f"{self.rng.randint(1, 9999)} {self.rng.choice(STREETS)} {self.rng.choice(STREET_TYPES)}"
        line2 = f"Suite {self.rng.randint(100, 899)}" if self.chance(0.1) else ""
        town, postal_prefix = self.rng.choice(TOWNS)
        return {
            "line1": street,
            "line2": line2,
            "locality": town,
            "region": "Example State",
            "postal_code": f"{postal_prefix}{self.rng.randint(0, 99):02d}",
        }


class NotEmpty(Exception):
    """The database has records of a model a step fills."""


STAFF_EMAIL = "demo-staff@example.org"
MEMBER_EMAIL = "demo-member@example.org"  # the people step links it to a member, for the portal


def _staff_user() -> Any:
    """The staff member the steps act as (merges, dismissals): ``demo-staff@example.org`` in the executive starter
    role, without a usable password."""
    from django.contrib.auth import get_user_model
    from django.contrib.auth.models import Group

    user = get_user_model().objects.filter(email=STAFF_EMAIL).first()
    if user is None:
        user = get_user_model().objects.create_user(STAFF_EMAIL, is_staff=True)  # no usable password
    user.groups.add(Group.objects.get(role__starter="executive"))
    return get_user_model().objects.get(pk=user.pk)  # no cached permissions


def build(*, members: int, seed: int, today: datetime.date | None = None) -> Demo:
    """Run every step in one transaction and return the ``Demo`` with its counts and example files. Raises
    ``NotEmpty`` when a model a step fills has rows already: demo data goes into an empty database only."""
    if members < 1:
        raise ValueError("members must be at least 1")
    with transaction.atomic():
        for step in steps():
            filled = [label for label in step.fills if django_apps.get_model(label).objects.exists()]
            if filled:
                raise NotEmpty(", ".join(filled))
        demo = Demo(
            members=members, rng=random.Random(seed), today=today or datetime.date.today(), staff=staff(_staff_user())
        )
        for step in steps():
            step.build(demo)
    return demo
