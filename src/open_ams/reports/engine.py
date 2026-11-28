# SPDX-License-Identifier: AGPL-3.0-or-later
"""Running a report (D-0072, D-0171): a checked definition compiled to ORM querysets, read with the reader's own
permissions, under a statement timeout.

A list report is one query of rows and columns. A summary report is one grouped query for its rows, one more per
level of subtotals and one for the grand total, so an average or a count of different values is right at every level
(never a sum of sums). Totals cover every row the filter finds, also when the row limit cuts the rows shown.

The ``Result`` holds plain values with what each column is, so the screen, the exports and a stored background run
show them the same way. Nothing here logs: the service records runs.
"""

import datetime
import gzip
import json
from collections.abc import Iterable
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db import OperationalError, connection, models, transaction
from django.db.models import Avg, Count, DateField, F, Max, Min, Q, StringAgg, Sum, TextField, Value
from django.db.models.functions import Cast, TruncDate, TruncDay, TruncMonth, TruncYear
from django.utils import formats
from django.utils.translation import gettext as _

from open_ams.lists import service as lists
from open_ams.permissions import Subject, can, can_see, scoped
from open_ams.reporting import Catalogue, CatalogueError, FieldType, ResolvedField, catalogue, filters
from open_ams.reports import definition as spec


class ReportRefused(Exception):
    """The reader may not run this report (a source or a field they may not use); the message is for them."""


class TooBig(Exception):
    """More rows than may be made at once: run it in the background."""


class TimedOut(Exception):
    """The database stopped the report at its statement timeout."""


# --- values ---


def encode(value: Any) -> Any:
    """A database value as JSON: dates as ISO text, decimals and identifiers as text."""
    if isinstance(value, datetime.datetime):
        return value.isoformat()
    if isinstance(value, datetime.date):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    return str(value)


def decode(kind: str, value: Any) -> Any:
    """An encoded value back as the database gave it, by the column's type."""
    if value is None:
        return None
    if kind == FieldType.DATE:
        return datetime.date.fromisoformat(value)
    if kind == FieldType.DATETIME:
        return datetime.datetime.fromisoformat(value)
    if kind in (FieldType.DECIMAL, FieldType.MONEY):
        return Decimal(value)
    return value


@dataclass(frozen=True)
class Header:
    """One column of a result: its label, the type of its values and how to show them."""

    label: str
    type: str
    choices: dict[str, str] = field(default_factory=dict)
    by: str = "value"  # for a date grouping: day, month or year
    number: bool = False
    key: str = ""  # the column's key in JSON output (D-0080): a field path, "path:month", "fn" or "fn:path"
    role: str = "column"  # "column", "group" or "summary"

    def as_json(self) -> dict:
        return {
            "label": self.label, "type": self.type, "choices": self.choices, "by": self.by, "number": self.number,
            "key": self.key, "role": self.role,
        }  # fmt: skip


@dataclass
class Row:
    kind: str  # "row", "subtotal" or "total"
    cells: list[Any]  # encoded values
    level: int = 0  # for a subtotal: how many groupings it holds
    drill: list[Any] | None = None  # the encoded group values the row stands for (summary reports)


@dataclass
class Result:
    shape: str
    headers: list[Header]
    rows: list[Row]
    count: int  # list: rows found (before the limit); summary: groups found
    truncated: bool = False  # cut by the row limit or the most a report may make
    group_count: int = 0  # the leading columns that are groupings (summary reports)

    def to_json(self) -> dict:
        return {
            "shape": self.shape,
            "headers": [h.as_json() for h in self.headers],
            "rows": [[r.kind, r.cells, r.level, r.drill] for r in self.rows],
            "count": self.count,
            "truncated": self.truncated,
            "group_count": self.group_count,
        }

    @classmethod
    def from_json(cls, data: dict) -> Result:
        return cls(
            shape=data["shape"],
            headers=[Header(**h) for h in data["headers"]],
            rows=[Row(kind, cells, level, drill) for kind, cells, level, drill in data["rows"]],
            count=data["count"],
            truncated=data["truncated"],
            group_count=data.get("group_count", 0),
        )

    def dump(self) -> bytes:
        return gzip.compress(json.dumps(self.to_json(), separators=(",", ":")).encode())

    @classmethod
    def load(cls, data: bytes) -> Result:
        return cls.from_json(json.loads(gzip.decompress(data)))

    def values(self, row: Row) -> list[Any]:
        """A row's values typed again (dates, decimals) for a spreadsheet."""
        return [decode(h.type, v) for h, v in zip(self.headers, row.cells, strict=True)]


def show(header: Header, value: Any) -> str:
    """An encoded value as the screen shows it."""
    if value is None or value == "":
        return ""
    if header.choices:
        return str(header.choices.get(str(value), value))
    if header.type == FieldType.BOOLEAN and isinstance(value, bool):
        return _("Yes") if value else _("No")
    typed = decode(header.type, value)
    if isinstance(typed, datetime.datetime):
        return formats.date_format(typed.astimezone(ZoneInfo(settings.ASSOCIATION_TIME_ZONE)), "SHORT_DATETIME_FORMAT")
    if isinstance(typed, datetime.date):
        if header.by == "year":
            return str(typed.year)
        if header.by == "month":
            return formats.date_format(typed, "YEAR_MONTH_FORMAT")
        return formats.date_format(typed, "SHORT_DATE_FORMAT")
    if isinstance(typed, Decimal):
        return formats.number_format(typed, 2, use_l10n=True)
    if isinstance(typed, float):
        return formats.number_format(Decimal(str(typed)), 2, use_l10n=True)
    return str(typed)


# --- the rows a report starts from ---


@dataclass(frozen=True)
class Prepared:
    """A definition ready to run for one reader: parameters filled in, hidden columns dropped."""

    definition: dict
    queryset: models.QuerySet
    columns: list[tuple[ResolvedField, str]]  # the columns the reader may see, with their labels
    hidden_columns: int


def _label(resolved: ResolvedField) -> str:
    return " / ".join([*(str(r.label or r.key) for r in resolved.relations), str(resolved.label)])


def as_of_day(value: Any, today: datetime.date) -> datetime.date:
    """An as-of date (ISO or relative): the last day of a relative period, so "last month" means its end."""
    return filters.date_range(value, today)[1]


def prepare(
    subject: Subject,
    definition: dict,
    parameters: dict[str, Any] | None = None,
    *,
    today: datetime.date,
    cat: Catalogue | None = None,
) -> Prepared:
    """The base queryset of a normalized definition for a reader, with the parameters' values filled in."""
    cat = cat or catalogue
    source_key = definition["source"]
    source = cat.source(source_key)
    if source.permission and not can(subject, source.permission):
        raise ReportRefused(_("You may not see these rows."))
    try:
        if any(not can_see(subject, source_key, p) for p in spec.needed_paths(definition)):
            raise ReportRefused(_("This report uses a field you may not see, so it shows you nothing."))
    except CatalogueError:
        raise ReportRefused(_("This report uses a field this install no longer has.")) from None
    values = check_parameters(definition, parameters, cat=cat)

    if definition["saved_list"]:
        saved_list = (
            lists.visible_lists(subject.user).filter(pk=definition["saved_list"]).first()
            if subject.user is not None
            else None
        )
        if saved_list is None:
            raise ReportRefused(_("The saved list this report starts from is gone or not shared with you."))
        try:
            queryset = lists.rows(subject, saved_list)
        except lists.ListRefused as error:
            raise ReportRefused(str(error)) from None
    else:
        queryset = scoped(subject, source_key)

    filled = filters.substitute({"version": filters.VERSION, "filter": definition["filter"]}, values)
    try:
        queryset = filters.apply(queryset, source_key, filled, today=today, catalogue=cat)
    except filters.FilterError as error:
        raise ReportRefused(str(error)) from None

    as_of = definition["as_of"]
    if isinstance(as_of, dict) and set(as_of) == {"param"}:
        as_of = values[as_of["param"]]
    if as_of is not None:
        queryset = _as_of(queryset, source_key, as_of_day(as_of, today), cat)

    columns = []
    hidden = 0
    for item in definition["columns"]:
        resolved = cat.resolve(source_key, item["field"])
        if can_see(subject, source_key, resolved.path):
            columns.append((resolved, item["label"] or _label(resolved)))
        else:
            hidden += 1
    return Prepared({**definition, "filter": filled["filter"]}, queryset, columns, hidden)


def check_parameters(definition: dict, given: dict[str, Any] | None, *, cat: Catalogue | None = None) -> dict:
    """The parameters' values, each checked as its default was; raises ``ReportRefused``."""
    cat = cat or catalogue
    values = spec.parameter_values(definition, given)
    for param in definition["parameters"]:
        value = values[param["key"]]
        if value == param["default"]:
            continue
        try:
            if not param["field"]:
                values[param["key"]] = filters.check_date(value)
                continue
            resolved = cat.resolve(definition["source"], param["field"])
            many = param["many"]
            op = "in" if many else "on" if resolved.type in spec.DATES else "eq"
            if many and not isinstance(value, list):
                value = [value]
            checked = filters.normalize(
                {"version": filters.VERSION, "filter": {"all": [{"field": param["field"], "op": op, "value": value}]}},
                definition["source"],
                catalogue=cat,
            )
        except filters.FilterError as error:
            raise ReportRefused(f"{param['label']}: {error}") from None
        values[param["key"]] = checked["filter"]["all"][0]["value"]
    return values


def _as_of(queryset: models.QuerySet, source_key: str, day: datetime.date, cat: Catalogue) -> models.QuerySet:
    """Rows in force on ``day``: started by then (or no start) and not ended before it (or no end)."""
    start, end = spec.dated_fields(cat, source_key)
    if not start:
        raise ReportRefused(_("These rows keep no dates in force, so the report cannot be run as of a date."))
    names = {"_asof_start": filters.value_expression(cat.resolve(source_key, start))}
    condition = Q(_asof_start__isnull=True) | Q(_asof_start__lte=day)
    if end:
        names["_asof_end"] = filters.value_expression(cat.resolve(source_key, end))
        condition &= Q(_asof_end__isnull=True) | Q(_asof_end__gte=day)
    inner = cat.source(source_key).get_model()._default_manager.annotate(**names).filter(condition)
    return queryset.filter(pk__in=inner.values("pk"))


# --- compiling ---


def _column_expression(resolved: ResolvedField) -> Any:
    if resolved.many:  # several related rows: one cell with their distinct values
        return StringAgg(Cast(resolved.expression(), TextField()), delimiter=Value(", "), distinct=True)
    return resolved.expression()


def _column_header(resolved: ResolvedField, label: str) -> Header:
    if resolved.many:
        return Header(label, FieldType.TEXT, key=resolved.path)
    choices = {str(k): str(v) for k, v in resolved.choices} if resolved.type is FieldType.CHOICE else {}
    return Header(label, resolved.type, choices, number=resolved.type in spec.NUMBERS, key=resolved.path)


def group_expression(resolved: ResolvedField, by: str) -> Any:
    """A grouping's value: the field's, or the day, month or year it falls in (where the association is)."""
    if by == "value":
        return resolved.expression()
    expression = resolved.expression()
    tz = ZoneInfo(settings.ASSOCIATION_TIME_ZONE) if resolved.type is FieldType.DATETIME else None
    if by == "day":
        return TruncDate(expression, tzinfo=tz) if tz else TruncDay(expression, output_field=DateField())
    trunc = TruncMonth if by == "month" else TruncYear
    return trunc(expression, output_field=DateField(), tzinfo=tz)


def _group_header(resolved: ResolvedField, by: str) -> Header:
    label = _label(resolved)
    if by != "value":
        title = f"{label} ({spec.GROUPINGS[by]})"
        return Header(title, FieldType.DATE, by=by, key=f"{resolved.path}:{by}", role="group")
    choices = {str(k): str(v) for k, v in resolved.choices} if resolved.type is FieldType.CHOICE else {}
    return Header(label, resolved.type, choices, key=resolved.path, role="group")


def _summary_expression(fn: str, resolved: ResolvedField | None) -> Any:
    if fn == "count":
        return Count("pk", distinct=True)
    assert resolved is not None
    expression = resolved.expression()
    return {
        "count_distinct": lambda: Count(expression, distinct=True),
        "sum": lambda: Sum(expression),
        "avg": lambda: Avg(expression),
        "min": lambda: Min(expression),
        "max": lambda: Max(expression),
    }[fn]()


def _summary_header(fn: str, resolved: ResolvedField | None, label: str) -> Header:
    function = spec.FUNCTIONS[fn]
    default = str(function.label) if resolved is None else f"{function.label}: {_label(resolved)}"
    if fn in ("count", "count_distinct"):
        kind = FieldType.INTEGER
    elif fn == "avg":
        kind = FieldType.DECIMAL
    else:
        kind = resolved.type
    key = fn if resolved is None else f"{fn}:{resolved.path}"
    return Header(label or default, kind, number=kind in spec.NUMBERS, key=key, role="summary")


def _order(name: str, desc: bool) -> Any:
    return F(name).desc(nulls_last=True) if desc else F(name).asc(nulls_last=True)


def _timeout(seconds: float | None) -> None:
    if seconds:
        with connection.cursor() as cursor:
            cursor.execute(f"SET LOCAL statement_timeout = {int(seconds * 1000)}")


def _cancelled(error: OperationalError) -> bool:
    return getattr(error.__cause__, "sqlstate", None) == "57014"


def run(
    prepared: Prepared,
    *,
    timeout: float | None,
    max_rows: int,
    cat: Catalogue | None = None,
) -> Result:
    """Run a prepared report. Raises ``TooBig`` past ``max_rows`` rows and ``TimedOut`` at the statement timeout."""
    cat = cat or catalogue
    try:
        with transaction.atomic():
            _timeout(timeout)
            if prepared.definition["shape"] == "list":
                return _run_list(prepared, max_rows)
            return _run_summary(prepared, max_rows, cat)
    except OperationalError as error:
        if _cancelled(error):
            raise TimedOut from None
        raise


def count(prepared: Prepared, *, timeout: float | None) -> int:
    """How many rows a prepared report finds (the dashboard's count tiles). Raises ``TimedOut`` at the timeout."""
    try:
        with transaction.atomic():
            _timeout(timeout)
            return prepared.queryset.count()
    except OperationalError as error:
        if _cancelled(error):
            raise TimedOut from None
        raise


def _run_list(prepared: Prepared, max_rows: int) -> Result:
    definition = prepared.definition
    headers = [_column_header(r, label) for r, label in prepared.columns]
    names = {f"_col_{i}": _column_expression(r) for i, (r, _label) in enumerate(prepared.columns)}
    count = prepared.queryset.count()
    limit = definition["limit"] or count
    wanted = min(count, limit)
    if wanted > max_rows:
        raise TooBig
    order = [_order(f"_col_{s['index']}", s["desc"]) for s in definition["sort"] if s["by"] == "column"]
    if not order:
        single = [f"_col_{i}" for i, (r, _label) in enumerate(prepared.columns) if not r.many]
        order = [F(n).asc(nulls_last=True) for n in single[:1]]
    queryset = prepared.queryset.annotate(**names).values_list(*names).order_by(*order, "pk")
    rows = [Row("row", [encode(v) for v in values]) for values in queryset[:wanted]]
    if definition["totals"]["grand_total"]:
        rows.append(Row("total", [_("%(count)s rows") % {"count": count}] + [None] * (len(headers) - 1)))
    return Result("list", headers, rows, count, truncated=wanted < count)


def _run_summary(prepared: Prepared, max_rows: int, cat: Catalogue) -> Result:
    definition = prepared.definition
    source_key = definition["source"]
    groups = [(cat.resolve(source_key, g["field"]), g["by"]) for g in definition["groups"]]
    summaries = [
        (s["fn"], cat.resolve(source_key, s["field"]) if s["field"] else None, s["label"])
        for s in definition["summaries"]
    ]
    group_names = [f"_g_{i}" for i in range(len(groups))]
    summary_names = [f"_s_{i}" for i in range(len(summaries))]
    aggregates = {n: _summary_expression(fn, r) for n, (fn, r, _label) in zip(summary_names, summaries, strict=True)}
    headers = [_group_header(r, by) for r, by in groups] + [_summary_header(fn, r, label) for fn, r, label in summaries]

    def grouped(depth: int) -> models.QuerySet:
        names = group_names[:depth]
        expressions = {n: group_expression(r, by) for n, (r, by) in zip(names, groups, strict=False)}
        queryset = prepared.queryset.annotate(**expressions)
        return queryset.values(*names).annotate(**aggregates)

    order = []
    for item in definition["sort"]:
        name = (group_names if item["by"] == "group" else summary_names)[item["index"]]
        order.append(_order(name, item["desc"]))
    order += [_order(n, False) for n in group_names]
    leaves_query = grouped(len(groups)).order_by(*order)
    count = leaves_query.count()
    wanted = min(count, definition["limit"] or count)
    if wanted > max_rows:
        raise TooBig
    leaves = list(leaves_query[:wanted])

    def cells(item: dict, depth: int) -> list[Any]:
        return [encode(item[n]) if i < depth else None for i, n in enumerate(group_names)] + [
            encode(item[n]) for n in summary_names
        ]

    def drill(item: dict, depth: int) -> list[Any]:
        return [encode(item[n]) for n in group_names[:depth]]

    subtotals: dict[int, dict[tuple, dict]] = {}
    if definition["totals"]["subtotals"]:
        for depth in range(1, len(groups)):
            subtotals[depth] = {tuple(drill(i, depth)): i for i in grouped(depth)}

    rows: list[Row] = []
    if subtotals:
        # Leaves in sorted order, kept together under each first-level value in the order it first appears.
        def place(items: list[dict], depth: int) -> None:
            if depth == len(groups):
                rows.extend(Row("row", cells(i, depth), depth, drill(i, depth)) for i in items)
                return
            blocks: dict[Any, list[dict]] = {}
            for item in items:
                blocks.setdefault(encode(item[group_names[depth - 1]]), []).append(item)
            for block in blocks.values():
                place(block, depth + 1)
                key = tuple(drill(block[0], depth))
                total = subtotals[depth].get(key)
                if total is not None:
                    rows.append(Row("subtotal", cells(total, depth), depth, list(key)))

        place(leaves, 1)
    else:
        rows = [Row("row", cells(i, len(groups)), len(groups), drill(i, len(groups))) for i in leaves]

    if definition["totals"]["grand_total"]:
        total = prepared.queryset.aggregate(**aggregates)
        rows.append(Row("total", [None] * len(groups) + [encode(total[n]) for n in summary_names], 0, []))
    return Result("summary", headers, rows, count, truncated=wanted < count, group_count=len(groups))


# --- drilling down ---


def drill_rows(prepared: Prepared, values: Iterable[Any], *, cat: Catalogue | None = None) -> models.QuerySet:
    """The base rows behind a summary row: those whose groupings have ``values`` (the first few groupings)."""
    cat = cat or catalogue
    definition = prepared.definition
    values = list(values)
    if len(values) > len(definition["groups"]):
        raise ReportRefused(_("That row is not in this report."))
    if not values:
        return prepared.queryset
    names, condition = {}, Q()
    for i, (group, value) in enumerate(zip(definition["groups"], values, strict=False)):
        resolved = cat.resolve(definition["source"], group["field"])
        names[f"_d_{i}"] = group_expression(resolved, group["by"])
        kind = FieldType.DATE if group["by"] != "value" else resolved.type
        try:
            typed = decode(kind, value)
        except TypeError, ValueError, ArithmeticError:
            raise ReportRefused(_("That row is not in this report.")) from None
        condition &= Q(**{f"_d_{i}__isnull": True}) if typed is None else Q(**{f"_d_{i}": typed})
    model = cat.source(definition["source"]).get_model()
    inner = model._default_manager.annotate(**names).filter(condition)
    return prepared.queryset.filter(pk__in=inner.values("pk"))


def drill_columns(prepared: Prepared, *, cat: Catalogue | None = None) -> list[lists.Column]:
    """The columns the drill-down shows: the report's (list columns or a summary's drill-down columns), or else the
    groupings' fields."""
    if prepared.columns:
        return [lists.Column(r.path, label, r) for r, label in prepared.columns]
    cat = cat or catalogue
    found = []
    source_key = prepared.definition["source"]
    for group in prepared.definition["groups"]:
        resolved = cat.resolve(source_key, group["field"])
        if resolved.path not in {c.path for c in found}:
            found.append(lists.Column(resolved.path, _label(resolved), resolved))
    return found
