# SPDX-License-Identifier: AGPL-3.0-or-later
"""Importers and ready-made mappings (D-0032, D-0136): what a module or a layer registers.

An importer knows one kind of record (people, say): the fields a column can be mapped to, the keys a row can be
matched on, which permissions a mapping needs, and how one row is written. The framework (``service.py``) does the
rest: reading the file, the test run, the job, the counts and the report.
"""

import contextvars
from collections.abc import Iterable
from collections.abc import Mapping as Values
from dataclasses import dataclass, field
from typing import Any

from django.db import models
from django.utils.functional import Promise

from open_ams.permissions import Subject


class Action:
    """What happened to a row (or would happen, in a test run)."""

    CREATE = "create"
    UPDATE = "update"
    UNCHANGED = "unchanged"
    ERROR = "error"

    ALL = (CREATE, UPDATE, UNCHANGED, ERROR)


@dataclass(frozen=True)
class ImportField:
    """A field a column can be mapped to. ``key`` is what saved mappings store: never rename one without keeping
    the old key working. ``required`` fields need a value when a row creates a record."""

    key: str
    label: str | Promise
    required: bool = False
    help_text: str | Promise = ""
    aliases: tuple[str | Promise, ...] = ()  # other column names that suggest this field ("Last name", "Surname")


@dataclass
class Outcome:
    """What ``Importer.apply`` did with one row. ``record`` is the record created or updated (its ``uuid``, if it
    has one, goes in the report); ``duplicates`` counts the possible duplicates flagged for staff; ``notes`` are
    short remarks for the report (never personal data in them beyond what the row itself holds)."""

    action: str
    record: models.Model | None = None
    duplicates: int = 0
    notes: list[str] = field(default_factory=list)


class Importer:
    """Base class of an importer. Subclasses set ``key`` and ``label`` and implement the methods below.

    ``apply`` raises ``django.core.exceptions.ValidationError`` for a row that cannot be written; the framework
    records the messages and rolls back that row alone.
    """

    key: str = ""
    label: str | Promise = ""

    def fields(self) -> list[ImportField]:
        """Every field a column can be mapped to, including any defined as data (custom fields)."""
        raise NotImplementedError

    def match_keys(self) -> list[str]:
        """The field keys a row can be matched on to find an existing record."""
        raise NotImplementedError

    def check_mapping(self, subject: Subject, fields: Iterable[str]) -> list[str]:
        """Problems with letting ``subject`` import into ``fields`` (missing permissions); empty when allowed."""
        raise NotImplementedError

    def apply(self, values: Values[str, str], *, match_on: str | None, subject: Subject) -> Outcome:
        """Write one row: ``values`` holds the mapped fields' text (blank cells left out), ``match_on`` the key used
        to find an existing record (or ``None`` to always create)."""
        raise NotImplementedError


@dataclass(frozen=True)
class Mapping:
    """A ready-made mapping a module or layer ships (the M1 member file, say): file column → field key."""

    key: str
    importer: str
    label: str | Promise
    columns: dict[str, str]
    match_on: str | None = None


# The import run whose row is being written, so an importer can link what it creates to the import (D-0166).
_current_run: contextvars.ContextVar[models.Model | None] = contextvars.ContextVar("import_run", default=None)


def current_run() -> models.Model | None:
    """The ``ImportRun`` whose row ``Importer.apply`` is writing (in a test run too), or ``None`` outside one."""
    return _current_run.get()


_importers: dict[str, Importer] = {}
_mappings: dict[str, Mapping] = {}


def register_importer(importer: Importer) -> Importer:
    if not importer.key:
        raise ValueError("an importer needs a key")
    if importer.key in _importers and _importers[importer.key] is not importer:
        raise ValueError(f"an importer {importer.key!r} is already registered")
    _importers[importer.key] = importer
    return importer


def register_mapping(*mappings: Mapping) -> None:
    for mapping in mappings:
        if mapping.key in _mappings and _mappings[mapping.key] != mapping:
            raise ValueError(f"a mapping {mapping.key!r} is already registered")
        _mappings[mapping.key] = mapping


def importer(key: str) -> Importer:
    try:
        return _importers[key]
    except KeyError:
        raise LookupError(f"no importer {key!r}") from None


def importers() -> list[Importer]:
    return sorted(_importers.values(), key=lambda i: i.key)


def mapping(key: str) -> Mapping:
    try:
        return _mappings[key]
    except KeyError:
        raise LookupError(f"no mapping {key!r}") from None


def mappings(importer_key: str | None = None) -> list[Mapping]:
    return sorted((m for m in _mappings.values() if importer_key in (None, m.importer)), key=lambda m: m.key)


def describe(value: Any) -> str:
    """The text of a cell: ``None`` becomes blank, whole numbers lose ``.0`` (Excel stores numbers as floats)."""
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()
