# SPDX-License-Identifier: AGPL-3.0-or-later
"""The filter language of saved lists and reports (D-0071, D-0072, D-0170): versioned JSON compiled to the ORM.

A filter is a group: ``{"all": [...]}`` (every item must hold) or ``{"any": [...]}`` (one is enough). Items are
conditions or groups again::

    {"all": [
        {"field": "family_name", "op": "starts_with", "value": "Ab"},
        {"any": [
            {"field": "memberships.status", "op": "in", "value": ["active", "provisional"]},
            {"field": "created_at", "op": "on", "value": {"relative": "last_days", "arg": 30}},
        ]},
    ]}

A condition names a catalogue field path from the list's source, an operator (``OPERATORS``; which ones a field
offers depends on its type) and a value. Date values are ISO dates (``"2026-01-31"``) or relative dates
(``{"relative": KEY, "arg": ...}``: today, the last or next N days, this or last month, calendar year or operating
year, D-0177), which resolve to a range of days on the day the filter runs: ``on`` means within
the range, ``before`` before its first day, ``after`` after its last day. Modules register relative dates of their
own (``register_relative_date``): memberships adds the membership year, requirements the current cycle of a rule.

Conditions on fields across a relation to several rows (a person's memberships) hold when one related row matches;
conditions in one group on the same relation are checked against the same related row.

The stored definition is ``{"version": 1, "filter": {...}}``; ``normalize`` checks one and returns it in canonical
form (current field keys, values parsed), ``apply`` filters a queryset with it. Nothing here checks permissions:
callers check ``paths(...)`` through the permission service before applying a filter (D-0106).
"""

import datetime
import uuid
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Any
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.db.models.functions import TruncDate
from django.utils.functional import Promise, lazy
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from open_ams import years
from open_ams.reporting.catalogue import Catalogue, CatalogueError, FieldType, ResolvedField

VERSION = 1
MAX_DEPTH = 4
MAX_CONDITIONS = 100
MAX_TEXT = 500


class FilterError(ValueError):
    """A definition that does not fit; the message is meant for staff."""


@dataclass(frozen=True)
class RelativeDate:
    """A date range worked out on the day a filter runs: ``resolve(today, arg)`` returns its first and last day.

    ``argument`` says what ``arg`` is: ``""`` (none), ``"days"`` (a whole number from 1 to 3660) or ``"choice"``
    (one of ``options()``, pairs of value and label). ``resolve`` raises ``FilterError`` when ``arg`` does not fit.
    """

    key: str
    label: str | Promise
    resolve: Callable[[datetime.date, Any], tuple[datetime.date, datetime.date]]
    argument: str = ""
    argument_label: str | Promise = ""
    options: Callable[[], list[tuple[str, str]]] | None = None


_relative: dict[str, RelativeDate] = {}


def register_relative_date(*items: RelativeDate) -> None:
    for item in items:
        if item.key in _relative:
            raise CatalogueError(f"Relative date {item.key!r} is registered twice")
        if item.argument not in {"", "days", "choice"}:
            raise CatalogueError(f"Relative date {item.key!r}: unknown argument {item.argument!r}")
        _relative[item.key] = item


def relative_dates() -> list[RelativeDate]:
    return list(_relative.values())


def _month_start(day: datetime.date, back: int = 0) -> datetime.date:
    month = day.month - 1 - back
    return datetime.date(day.year + month // 12, month % 12 + 1, 1)


def _month(today: datetime.date, back: int) -> tuple[datetime.date, datetime.date]:
    start = _month_start(today, back)
    return start, _month_start(today, back - 1) - datetime.timedelta(days=1)


def _calendar_year(today: datetime.date, back: int) -> tuple[datetime.date, datetime.date]:
    return datetime.date(today.year - back, 1, 1), datetime.date(today.year - back, 12, 31)


def _with_span(label: Promise, dates: Callable[[datetime.date], tuple[datetime.date, datetime.date]]) -> Promise:
    """``label`` followed by the year it means today, worked out each time it is shown (D-0177)."""
    return lazy(lambda: f"{label}: {years.span(*dates(years.today()))}", str)()


register_relative_date(
    RelativeDate("today", gettext_lazy("today"), lambda t, a: (t, t)),
    RelativeDate(
        "last_days",
        gettext_lazy("in the last … days (to today)"),
        lambda t, a: (t - datetime.timedelta(days=a), t),
        argument="days",
        argument_label=gettext_lazy("days"),
    ),
    RelativeDate(
        "next_days",
        gettext_lazy("in the next … days (from today)"),
        lambda t, a: (t, t + datetime.timedelta(days=a)),
        argument="days",
        argument_label=gettext_lazy("days"),
    ),
    RelativeDate("this_month", gettext_lazy("this month"), lambda t, a: _month(t, 0)),
    RelativeDate("last_month", gettext_lazy("last month"), lambda t, a: _month(t, 1)),
    RelativeDate(
        "this_year",
        _with_span(gettext_lazy("this calendar year"), lambda t: _calendar_year(t, 0)),
        lambda t, a: _calendar_year(t, 0),
    ),
    RelativeDate(
        "last_year",
        _with_span(gettext_lazy("last calendar year"), lambda t: _calendar_year(t, 1)),
        lambda t, a: _calendar_year(t, 1),
    ),
    RelativeDate(
        "this_operating_year",
        _with_span(gettext_lazy("this operating year"), lambda t: years.operating_year(t, 0)),
        lambda t, a: years.operating_year(t, 0),
    ),
    RelativeDate(
        "last_operating_year",
        _with_span(gettext_lazy("last operating year"), lambda t: years.operating_year(t, 1)),
        lambda t, a: years.operating_year(t, 1),
    ),
)


# Operators: what each needs as a value and which field types offer it.
_ALL = frozenset(FieldType)
_NUMBERS = frozenset({FieldType.INTEGER, FieldType.DECIMAL, FieldType.MONEY})
_DATES = frozenset({FieldType.DATE, FieldType.DATETIME})
_EQUAL = frozenset({FieldType.TEXT, FieldType.CHOICE, FieldType.UUID, *_NUMBERS})


@dataclass(frozen=True)
class Operator:
    key: str
    label: str | Promise
    types: frozenset[FieldType]
    value: str  # "none", "one", "list" or "two"


OPERATORS: dict[str, Operator] = {
    op.key: op
    for op in (
        Operator("eq", gettext_lazy("is"), _EQUAL, "one"),
        Operator("ne", gettext_lazy("is not"), _EQUAL, "one"),
        Operator("in", gettext_lazy("is one of"), frozenset({FieldType.TEXT, FieldType.CHOICE}), "list"),
        Operator("not_in", gettext_lazy("is none of"), frozenset({FieldType.TEXT, FieldType.CHOICE}), "list"),
        Operator("contains", gettext_lazy("contains"), frozenset({FieldType.TEXT}), "one"),
        Operator("not_contains", gettext_lazy("does not contain"), frozenset({FieldType.TEXT}), "one"),
        Operator("starts_with", gettext_lazy("starts with"), frozenset({FieldType.TEXT}), "one"),
        Operator("lt", gettext_lazy("is less than"), _NUMBERS, "one"),
        Operator("lte", gettext_lazy("is at most"), _NUMBERS, "one"),
        Operator("gt", gettext_lazy("is more than"), _NUMBERS, "one"),
        Operator("gte", gettext_lazy("is at least"), _NUMBERS, "one"),
        Operator("between", gettext_lazy("is between"), _NUMBERS | _DATES, "two"),
        Operator("on", gettext_lazy("is on or within"), _DATES, "one"),
        Operator("before", gettext_lazy("is before"), _DATES, "one"),
        Operator("after", gettext_lazy("is after"), _DATES, "one"),
        Operator("on_or_before", gettext_lazy("is on or before"), _DATES, "one"),
        Operator("on_or_after", gettext_lazy("is on or after"), _DATES, "one"),
        Operator("is_true", gettext_lazy("is yes"), frozenset({FieldType.BOOLEAN}), "none"),
        Operator("is_false", gettext_lazy("is no"), frozenset({FieldType.BOOLEAN}), "none"),
        Operator("empty", gettext_lazy("is empty"), _ALL, "none"),
        Operator("not_empty", gettext_lazy("is not empty"), _ALL, "none"),
    )
}


def operators_for(field_type: FieldType) -> list[Operator]:
    return [op for op in OPERATORS.values() if field_type in op.types]


def empty() -> dict[str, Any]:
    return {"version": VERSION, "filter": {"all": []}}


# --- checking ---


def _group_items(node: Any) -> tuple[str, list[Any]]:
    if not isinstance(node, dict) or len(node) != 1 or not ({"all", "any"} & node.keys()):
        raise FilterError(_("A group needs exactly one of “all” or “any”."))
    kind = "all" if "all" in node else "any"
    items = node[kind]
    if not isinstance(items, list):
        raise FilterError(_("A group holds a list of conditions."))
    return kind, items


def _parse_date(value: Any) -> Any:
    if isinstance(value, dict):
        key = value.get("relative")
        relative = _relative.get(key) if isinstance(key, str) else None
        if relative is None:
            raise FilterError(_("Unknown relative date %(key)s.") % {"key": key})
        arg = value.get("arg")
        if relative.argument == "days":
            try:
                arg = int(arg)
            except TypeError, ValueError:
                raise FilterError(_("Give a number of days.")) from None
            if not 1 <= arg <= 3660:
                raise FilterError(_("The number of days must be from 1 to 3660."))
        elif relative.argument == "choice":
            options = {str(k) for k, _label in (relative.options() if relative.options else [])}
            if str(arg) not in options:
                raise FilterError(_("Choose a value for “%(label)s”.") % {"label": relative.label})
            arg = str(arg)
        else:
            arg = None
        return {"relative": relative.key, "arg": arg} if arg is not None else {"relative": relative.key}
    try:
        return datetime.date.fromisoformat(str(value)).isoformat()
    except ValueError:
        raise FilterError(_("“%(value)s” is not a date (YYYY-MM-DD).") % {"value": value}) from None


def check_date(value: Any) -> Any:
    """A date value (ISO date or relative date) in canonical form, or ``FilterError``: for a report's as-of date."""
    return _parse_date(value)


def _parse_value(resolved: ResolvedField, value: Any) -> Any:
    kind = resolved.type
    if kind in _DATES:
        return _parse_date(value)
    if isinstance(value, (dict, list)) or value is None:
        raise FilterError(_("“%(field)s” needs a single value.") % {"field": resolved.label})
    text = str(value).strip()
    try:
        if kind is FieldType.INTEGER:
            return int(text)
        if kind in {FieldType.DECIMAL, FieldType.MONEY}:
            number = Decimal(text)
            if not number.is_finite():
                raise InvalidOperation
            return str(number)
        if kind is FieldType.UUID:
            return str(uuid.UUID(text))
    except ValueError, InvalidOperation:
        raise FilterError(
            _("“%(value)s” does not fit “%(field)s”.") % {"value": text, "field": resolved.label}
        ) from None
    if kind is FieldType.CHOICE and resolved.choices:
        known = {str(k): k for k, _label in resolved.choices}
        if text not in known:
            raise FilterError(
                _("“%(value)s” is not a choice of “%(field)s”.") % {"value": text, "field": resolved.label}
            )
    if not text:
        raise FilterError(_("Give a value for “%(field)s”.") % {"field": resolved.label})
    return text[:MAX_TEXT]


def _is_param(value: Any) -> bool:
    return isinstance(value, dict) and set(value) == {"param"}


def _normalize_condition(
    catalogue: Catalogue, source_key: str, node: dict, params: dict[str, Any] | None = None
) -> dict:
    if set(node) - {"field", "op", "value"}:
        raise FilterError(_("A condition holds only a field, an operator and a value."))
    try:
        resolved = catalogue.resolve(source_key, str(node.get("field", "")))
    except CatalogueError:
        raise FilterError(_("Unknown field %(field)s.") % {"field": node.get("field")}) from None
    if not resolved.field.filterable:
        raise FilterError(_("“%(field)s” cannot be filtered on.") % {"field": resolved.label})
    op = OPERATORS.get(str(node.get("op", "")))
    if op is None or resolved.type not in op.types:
        raise FilterError(_("“%(field)s” does not offer that operator.") % {"field": resolved.label})
    out: dict[str, Any] = {"field": resolved.path, "op": op.key}
    value = node.get("value")
    if _is_param(value):  # a report's run-time parameter: checked with its sample value, kept as the reference
        key = value["param"]
        if params is None or key not in params:
            raise FilterError(_("Unknown parameter %(key)s.") % {"key": key})
        if op.value not in {"one", "list"}:
            raise FilterError(_("“%(field)s” cannot take a parameter with that operator.") % {"field": resolved.label})
        _normalize_condition(catalogue, source_key, {**node, "value": params[key]})
        out["value"] = {"param": key}
        return out
    if op.value == "one":
        out["value"] = _parse_value(resolved, value)
    elif op.value == "list":
        if not isinstance(value, list) or not value:
            raise FilterError(_("Choose at least one value for “%(field)s”.") % {"field": resolved.label})
        out["value"] = sorted({_parse_value(resolved, v) for v in value[:MAX_CONDITIONS]})
    elif op.value == "two":
        if not isinstance(value, list) or len(value) != 2:
            raise FilterError(_("“Between” needs two values."))
        out["value"] = [_parse_value(resolved, v) for v in value]
    return out


def normalize(
    definition: Any, source_key: str, *, catalogue: Catalogue | None = None, params: dict[str, Any] | None = None
) -> dict[str, Any]:
    """Check a stored definition against the catalogue; return it in canonical form, or raise ``FilterError``.

    ``params`` allows a report's parameters (D-0171): a condition's value ``{"param": KEY}`` is checked with the
    sample value ``params[KEY]`` and kept as the reference; ``substitute`` puts the values in before ``apply``.
    """
    if catalogue is None:
        from open_ams.reporting import catalogue
    if not isinstance(definition, dict) or definition.get("version") != VERSION:
        raise FilterError(_("This filter was made by a version this install does not know."))
    count = 0

    def walk(node: Any, depth: int) -> dict:
        nonlocal count
        if depth > MAX_DEPTH:
            raise FilterError(_("Groups go at most %(depth)s deep.") % {"depth": MAX_DEPTH})
        kind, items = _group_items(node)
        out = []
        for item in items:
            if isinstance(item, dict) and ({"all", "any"} & item.keys()):
                out.append(walk(item, depth + 1))
            elif isinstance(item, dict):
                count += 1
                if count > MAX_CONDITIONS:
                    raise FilterError(_("A filter holds at most %(count)s conditions.") % {"count": MAX_CONDITIONS})
                out.append(_normalize_condition(catalogue, source_key, item, params))
            else:
                raise FilterError(_("A group holds conditions and groups."))
        return {kind: out}

    return {"version": VERSION, "filter": walk(definition.get("filter", {"all": []}), 1)}


def paths(definition: dict) -> list[str]:
    """Every field path a (normalized) definition filters on, in order, once each."""
    found: list[str] = []

    def walk(node: dict) -> None:
        for item in next(iter(node.values())):
            if "field" in item:
                if item["field"] not in found:
                    found.append(item["field"])
            else:
                walk(item)

    walk(definition["filter"])
    return found


def parameter_uses(definition: dict) -> list[tuple[str, dict]]:
    """Each condition of a (normalized) definition that takes a parameter, with the parameter's key."""
    return [(c["value"]["param"], c) for c in conditions(definition) if _is_param(c.get("value"))]


def substitute(definition: dict, values: dict[str, Any]) -> dict:
    """The definition with each ``{"param": KEY}`` value replaced by ``values[KEY]`` (normalize it again after)."""

    def walk(node: dict) -> dict:
        kind, items = next(iter(node.items()))
        out = []
        for item in items:
            if "field" not in item:
                out.append(walk(item))
            elif _is_param(item.get("value")):
                out.append({**item, "value": values[item["value"]["param"]]})
            else:
                out.append(item)
        return {kind: out}

    return {**definition, "filter": walk(definition["filter"])}


# --- compiling ---


def date_range(value: Any, today: datetime.date) -> tuple[datetime.date, datetime.date]:
    """A (normalized) date value as its first and last day."""
    if isinstance(value, dict):
        return _relative[value["relative"]].resolve(today, value.get("arg"))
    day = datetime.date.fromisoformat(value)
    return day, day


def _typed(resolved: ResolvedField, value: Any) -> Any:
    if resolved.type in {FieldType.DECIMAL, FieldType.MONEY}:
        return Decimal(value)
    if resolved.type is FieldType.CHOICE and resolved.choices:
        return {str(k): k for k, _label in resolved.choices}[value]
    return value


def _condition_q(name: str, resolved: ResolvedField, node: dict, today: datetime.date) -> Q:
    op, value, kind = node["op"], node.get("value"), resolved.type
    if op == "empty":
        return Q(**{f"{name}__isnull": True}) | (Q(**{name: ""}) if kind is FieldType.TEXT else Q(pk__in=[]))
    if op == "not_empty":
        q = Q(**{f"{name}__isnull": False})
        return q & ~Q(**{name: ""}) if kind is FieldType.TEXT else q
    if op in {"is_true", "is_false"}:
        return Q(**{name: op == "is_true"})
    if kind in _DATES:
        if op == "between":
            (start, _end), (_start, end) = date_range(value[0], today), date_range(value[1], today)
            return Q(**{f"{name}__gte": start, f"{name}__lte": end})
        start, end = date_range(value, today)
        return {
            "on": Q(**{f"{name}__gte": start, f"{name}__lte": end}),
            "before": Q(**{f"{name}__lt": start}),
            "after": Q(**{f"{name}__gt": end}),
            "on_or_before": Q(**{f"{name}__lte": end}),
            "on_or_after": Q(**{f"{name}__gte": start}),
        }[op]
    text = kind is FieldType.TEXT
    if op == "eq":
        return Q(**{f"{name}__iexact" if text else name: _typed(resolved, value)})
    if op == "ne":
        return Q(**{f"{name}__isnull": True}) | ~Q(**{f"{name}__iexact" if text else name: _typed(resolved, value)})
    if op == "in":
        return Q(**{f"{name}__in": [_typed(resolved, v) for v in value]})
    if op == "not_in":
        return Q(**{f"{name}__isnull": True}) | ~Q(**{f"{name}__in": [_typed(resolved, v) for v in value]})
    if op == "contains":
        return Q(**{f"{name}__icontains": value})
    if op == "not_contains":
        return Q(**{f"{name}__isnull": True}) | ~Q(**{f"{name}__icontains": value})
    if op == "starts_with":
        return Q(**{f"{name}__istartswith": value})
    if op == "between":
        return Q(**{f"{name}__gte": _typed(resolved, value[0]), f"{name}__lte": _typed(resolved, value[1])})
    return Q(**{f"{name}__{op}": _typed(resolved, value)})


def value_expression(resolved: ResolvedField) -> Any:
    """The field's value as filters compare it: a date-time becomes the day it falls on where the association is."""
    expression = resolved.expression()
    if resolved.type is FieldType.DATETIME:
        return TruncDate(expression, tzinfo=ZoneInfo(settings.ASSOCIATION_TIME_ZONE))
    return expression


def apply(
    queryset: models.QuerySet,
    source_key: str,
    definition: dict,
    *,
    today: datetime.date,
    catalogue: Catalogue | None = None,
) -> models.QuerySet:
    """``queryset`` (rows of the source's model) narrowed by a normalized definition. Each row appears once."""
    if catalogue is None:
        from open_ams.reporting import catalogue
    names: dict[str, str] = {}
    resolved: dict[str, ResolvedField] = {}
    for index, path in enumerate(paths(definition)):
        names[path] = f"_filter_{index}"
        resolved[path] = catalogue.resolve(source_key, path)

    def walk(node: dict) -> Q:
        kind, items = next(iter(node.items()))
        parts = [
            _condition_q(names[i["field"]], resolved[i["field"]], i, today) if "field" in i else walk(i) for i in items
        ]
        if not parts:
            return Q()
        combined = parts[0]
        for part in parts[1:]:
            combined = combined & part if kind == "all" else combined | part
        return combined

    condition = walk(definition["filter"])
    if not names:
        return queryset
    source = catalogue.source(source_key)
    inner = (
        source.get_model()
        ._default_manager.annotate(**{names[p]: value_expression(r) for p, r in resolved.items()})
        .filter(condition)
    )
    return queryset.filter(pk__in=inner.values("pk"))


def conditions(definition: dict) -> Iterable[dict]:
    """Every condition of a definition, depth first."""

    def walk(node: dict) -> Iterable[dict]:
        for item in next(iter(node.values())):
            yield from ([item] if "field" in item else walk(item))

    return list(walk(definition["filter"]))
