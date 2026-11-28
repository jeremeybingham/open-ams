# SPDX-License-Identifier: AGPL-3.0-or-later
"""The catalogue of what can be reported on: sources, their fields and relations (D-0070, D-0101, D-0131).

The catalogue is a registry built in code when Django starts; it has no tables. Each app declares its sources in a
``catalogue.py`` module, found at start-up like ``admin.py``. Nothing is checked against the models at registration
time (the other apps may not have registered yet); ``manage.py check`` and the test suite do that (``checks.py``).
"""

import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from django.core.exceptions import FieldDoesNotExist
from django.db import models
from django.db.models import Expression, F
from django.utils.functional import Promise

KEY_PATTERN = re.compile(r"^[a-z][a-z0-9_]*$")


class FieldType(StrEnum):
    """What a field holds; it decides the filter operators, formats and sums the lists and the builder offer."""

    TEXT = "text"
    INTEGER = "integer"
    DECIMAL = "decimal"
    MONEY = "money"  # a Decimal amount in the association's currency (D-0021)
    BOOLEAN = "boolean"
    DATE = "date"
    DATETIME = "datetime"  # stored in UTC, shown in the association's time zone
    CHOICE = "choice"  # one of a fixed list of values; ``choices`` gives the labels
    UUID = "uuid"


# Django model field classes and the type they report as, most specific first. A decimal field is DECIMAL unless the
# catalogue field says MONEY.
_MODEL_FIELD_TYPES: tuple[tuple[type[models.Field], FieldType], ...] = (
    (models.BooleanField, FieldType.BOOLEAN),
    (models.DateTimeField, FieldType.DATETIME),
    (models.DateField, FieldType.DATE),
    (models.DecimalField, FieldType.DECIMAL),
    (models.IntegerField, FieldType.INTEGER),
    (models.AutoField, FieldType.INTEGER),
    (models.BigAutoField, FieldType.INTEGER),
    (models.UUIDField, FieldType.UUID),
    (models.CharField, FieldType.TEXT),
    (models.TextField, FieldType.TEXT),
)


class CatalogueError(Exception):
    """A registration or a lookup that does not fit the catalogue."""


def _check_key(kind: str, key: str) -> None:
    if not KEY_PATTERN.match(key):
        raise CatalogueError(f"{kind} key {key!r} must be lower-case letters, digits and underscores")


@dataclass(frozen=True)
class Field:
    """One column a report can show, filter on, group by or sum.

    ``key`` is public: saved lists, reports and published report URLs use it, so it is never renamed or removed
    without the deprecation policy (D-0070). A renamed field lists its old keys in ``former_keys``; old keys still
    resolve, to the new field.

    The value comes from ``path`` (an ORM lookup on the source's model, ``"last_name"`` or ``"office__name"``;
    defaults to ``key``) or, for a computed field, from ``expression``: a function given the lookup prefix of the
    source (``""``, or ``"person__"`` when reached through a relation) that returns an ORM expression, for example
    ``lambda p: ExtractYear(F(p + "joined_on"))``. Either way it works in filters and grouping, not only on screen.

    ``permission`` names an action permission needed to see the field (D-0106 checks it). ``sensitive`` marks the
    fields of D-0101 (birth date, gender, demographics...): they need the separate sensitive-data permission
    everywhere. ``personal`` says whether the field is personal data; it decides where it may appear without a login
    (D-0081). Fields are personal unless declared otherwise; a sensitive field is always personal.

    ``dated`` marks a field that is one of a row's own dates in force (a term's start and end, a membership's join and
    end): a report with an as-of date filters on those. Every other field holds its current value only, and the field
    tree says so (D-0152).
    """

    key: str
    label: str | Promise = ""
    type: FieldType | None = None
    path: str = ""
    expression: Callable[[str], Expression] | None = None
    choices: tuple[tuple[Any, str | Promise], ...] = ()
    filterable: bool = True
    groupable: bool = False
    summable: bool = False
    permission: str = ""
    sensitive: bool = False
    personal: bool = True
    former_keys: tuple[str, ...] = ()
    help_text: str | Promise = ""
    dated: bool = False

    def __post_init__(self) -> None:
        _check_key("Field", self.key)
        for old in self.former_keys:
            _check_key("Former field", old)
        if self.path and self.expression is not None:
            raise CatalogueError(f"Field {self.key!r} has both a path and an expression")
        if self.expression is not None and (self.type is None or not self.label):
            raise CatalogueError(f"Computed field {self.key!r} needs a type and a label")
        if self.sensitive and not self.personal:
            raise CatalogueError(f"Field {self.key!r} is sensitive, so it is personal data")
        if self.summable and self.type not in {None, FieldType.INTEGER, FieldType.DECIMAL, FieldType.MONEY}:
            raise CatalogueError(f"Field {self.key!r} of type {self.type} cannot be summed")

    @property
    def lookup(self) -> str:
        """The ORM lookup of a stored field, relative to its source's model."""
        return self.path or self.key

    @property
    def computed(self) -> bool:
        return self.expression is not None


@dataclass(frozen=True)
class Relation:
    """A link from one source to another, followed with a dot in a field path: ``person.last_name``.

    ``path`` is the ORM lookup from this source's model to the target source's model (defaults to ``key``). ``many``
    marks a link to several rows (a person's memberships): following it in a column repeats the row, so lists and
    the builder treat it differently. Relation keys are public like field keys.
    """

    key: str
    target: str
    label: str | Promise = ""
    path: str = ""
    many: bool = False
    former_keys: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        _check_key("Relation", self.key)
        for old in self.former_keys:
            _check_key("Former relation", old)

    @property
    def lookup(self) -> str:
        return self.path or self.key


@dataclass(frozen=True)
class Source:
    """A kind of row a report can start from: people, memberships, invoices...

    ``model`` is a model class or an ``"app_label.ModelName"`` string. ``queryset`` optionally narrows the rows
    (only open invoices, say); record scopes (D-0106) are applied on top by the permission service. ``permission``
    is needed to use the source at all, including through a relation.
    """

    key: str
    model: type[models.Model] | str
    label: str | Promise
    fields: tuple[Field, ...] = ()
    relations: tuple[Relation, ...] = ()
    permission: str = ""
    queryset: Callable[[models.QuerySet], models.QuerySet] | None = None
    help_text: str | Promise = ""

    def __post_init__(self) -> None:
        _check_key("Source", self.key)
        seen: set[str] = set()
        for item in (*self.fields, *self.relations):
            for name in (item.key, *item.former_keys):
                if name in seen:
                    raise CatalogueError(f"Source {self.key!r} uses the key {name!r} twice")
                seen.add(name)

    def get_model(self) -> type[models.Model]:
        if isinstance(self.model, str):
            from django.apps import apps

            return apps.get_model(self.model)
        return self.model

    def get_queryset(self) -> models.QuerySet:
        queryset = self.get_model()._default_manager.all()
        return self.queryset(queryset) if self.queryset is not None else queryset

    def field(self, key: str) -> Field | None:
        return next((f for f in self.fields if key == f.key or key in f.former_keys), None)

    def relation(self, key: str) -> Relation | None:
        return next((r for r in self.relations if key == r.key or key in r.former_keys), None)


@dataclass(frozen=True)
class ResolvedField:
    """A field path resolved from a starting source: everything a list, report or permission check needs.

    ``path`` is the canonical dotted path (former keys replaced by current ones). ``permissions`` holds every
    permission named on the sources and the field along the way. ``many`` is true when a relation to several rows
    was followed.
    """

    source: Source
    path: str
    field: Field
    sources: tuple[Source, ...]
    relations: tuple[Relation, ...]
    lookup_prefix: str
    type: FieldType
    label: str | Promise
    choices: tuple[tuple[Any, str | Promise], ...]
    permissions: frozenset[str]
    many: bool

    @property
    def sensitive(self) -> bool:
        return self.field.sensitive

    @property
    def personal(self) -> bool:
        return self.field.personal

    @property
    def lookup(self) -> str:
        """The ORM lookup from the starting source (computed fields have none; use ``expression()``)."""
        if self.field.computed:
            raise CatalogueError(f"{self.path!r} is computed; use expression()")
        return self.lookup_prefix + self.field.lookup

    def expression(self) -> Expression:
        """An ORM expression for the value, for ``annotate()``, ``filter()`` and ``values()``."""
        if self.field.expression is not None:
            return self.field.expression(self.lookup_prefix)
        return F(self.lookup)


@dataclass
class Catalogue:
    """The registry. The application uses the one in ``open_ams.reporting``; tests may build their own."""

    _sources: dict[str, Source] = field(default_factory=dict)

    def register(self, *sources: Source) -> None:
        for source in sources:
            if source.key in self._sources:
                raise CatalogueError(f"Source {source.key!r} is registered twice")
            self._sources[source.key] = source

    def extend(self, source_key: str, *, fields: Iterable[Field] = (), relations: Iterable[Relation] = ()) -> None:
        """Add fields and relations to a registered source: how a layer adds to a core source (D-0025)."""
        old = self.source(source_key)
        self._sources[source_key] = Source(
            key=old.key,
            model=old.model,
            label=old.label,
            fields=(*old.fields, *fields),
            relations=(*old.relations, *relations),
            permission=old.permission,
            queryset=old.queryset,
            help_text=old.help_text,
        )

    def sources(self) -> list[Source]:
        return list(self._sources.values())

    def source(self, key: str) -> Source:
        try:
            return self._sources[key]
        except KeyError:
            raise CatalogueError(f"No source {key!r}") from None

    def resolve(self, source_key: str, path: str) -> ResolvedField:
        """Resolve a dotted field path such as ``"person.office.name"`` from a starting source."""
        start = self.source(source_key)
        current = start
        *hops, last = path.split(".")
        sources: list[Source] = [start]
        relations: list[Relation] = []
        permissions = {start.permission}
        prefix = ""
        many = False
        canonical: list[str] = []
        for hop in hops:
            relation = current.relation(hop)
            if relation is None:
                raise CatalogueError(f"Source {current.key!r} has no relation {hop!r}")
            current = self.source(relation.target)
            sources.append(current)
            relations.append(relation)
            permissions.add(current.permission)
            prefix += relation.lookup + "__"
            many = many or relation.many
            canonical.append(relation.key)
        found = current.field(last)
        if found is None:
            raise CatalogueError(f"Source {current.key!r} has no field {last!r}")
        permissions.add(found.permission)
        canonical.append(found.key)
        model_field = None if found.computed else _model_field(current.get_model(), found.lookup)
        return ResolvedField(
            source=start,
            path=".".join(canonical),
            field=found,
            sources=tuple(sources),
            relations=tuple(relations),
            lookup_prefix=prefix,
            type=found.type or _infer_type(model_field),
            label=found.label or (model_field.verbose_name if model_field is not None else found.key),
            choices=found.choices or tuple(getattr(model_field, "choices", None) or ()),
            permissions=frozenset(permissions - {""}),
            many=many,
        )

    def paths(self, source_key: str, *, depth: int = 1) -> list[str]:
        """Every field path reachable from a source, following relations up to ``depth`` hops."""
        found: list[str] = []

        def walk(source: Source, prefix: str, left: int) -> None:
            found.extend(prefix + f.key for f in source.fields)
            if left:
                for relation in source.relations:
                    walk(self.source(relation.target), prefix + relation.key + ".", left - 1)

        walk(self.source(source_key), "", depth)
        return found


def _model_field(model: type[models.Model], lookup: str) -> models.Field:
    """Follow an ORM lookup such as ``office__name`` to the model field at its end."""
    *hops, last = lookup.split("__")
    for hop in hops:
        related = model._meta.get_field(hop)
        if related.related_model is None:
            raise FieldDoesNotExist(f"{model.__name__}.{hop} is not a relation")
        model = related.related_model
    return model._meta.get_field(last)


def _infer_type(model_field: Any) -> FieldType:
    if getattr(model_field, "choices", None):
        return FieldType.CHOICE
    for cls, kind in _MODEL_FIELD_TYPES:
        if isinstance(model_field, cls):
            return kind
    raise CatalogueError(f"Cannot tell the type of {model_field!r}; give the catalogue field a type")
