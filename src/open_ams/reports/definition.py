# SPDX-License-Identifier: AGPL-3.0-or-later
"""The report definition (D-0072, D-0171): versioned JSON checked against the catalogue, never SQL.

::

    {
      "version": 1,
      "source": "memberships",                 # the rows the report starts from (a catalogue source)
      "shape": "summary",                      # "list" (rows and columns) or "summary" (grouped rows)
      "saved_list": null,                      # or a saved list's id: the report starts from its rows
      "filter": {"all": [...]},                # the saved-list filter language; a value may be {"param": KEY}
      "columns": [{"field": "person.name", "label": ""}],     # list: the columns; summary: the drill-down's
      "groups": [{"field": "type", "by": "value"}],           # summary: value, or day/month/year of a date
      "summaries": [{"fn": "count", "field": "", "label": ""}],  # count, count_distinct, sum, avg, min, max
      "totals": {"subtotals": true, "grand_total": true},
      "sort": [{"by": "summary", "index": 0, "desc": true}],  # by a column, a group or a summary
      "limit": null,
      "parameters": [{"key": "from", "label": "From", "default": "2026-01-01"}],
      "as_of": null                            # or a date, a relative date or {"param": KEY}
    }

``normalize`` checks a definition and returns it in canonical form (current field keys, parsed values, the field
each parameter stands for); it raises ``DefinitionError`` with a message for staff. ``migrate`` brings a definition
made by an older version of the format up to ``VERSION``; there are no older versions yet. Nothing here checks
permissions: ``access_problem`` does that for one reader.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

from django.utils.functional import Promise
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from open_ams.reporting import Catalogue, CatalogueError, FieldType, ResolvedField, filters

VERSION = 1
SHAPES = ("list", "summary")
MAX_COLUMNS = 30
MAX_GROUPS = 3
MAX_SUMMARIES = 10
MAX_SORT = 3
MAX_PARAMETERS = 10
MAX_LIMIT = 100_000
MAX_LABEL = 100

NUMBERS = frozenset({FieldType.INTEGER, FieldType.DECIMAL, FieldType.MONEY})
DATES = frozenset({FieldType.DATE, FieldType.DATETIME})


class DefinitionError(ValueError):
    """A definition that does not fit; the message is meant for staff."""


@dataclass(frozen=True)
class Function:
    key: str
    label: str | Promise
    types: frozenset[FieldType] | None  # None: counts rows and takes no field


FUNCTIONS: dict[str, Function] = {
    f.key: f
    for f in (
        Function("count", gettext_lazy("number of rows"), None),
        Function("count_distinct", gettext_lazy("number of different values"), frozenset(FieldType)),
        Function("sum", gettext_lazy("total"), NUMBERS),
        Function("avg", gettext_lazy("average"), NUMBERS),
        Function("min", gettext_lazy("lowest"), NUMBERS | DATES),
        Function("max", gettext_lazy("highest"), NUMBERS | DATES),
    )
}

GROUPINGS: dict[str, str | Promise] = {
    "value": gettext_lazy("each value"),
    "day": gettext_lazy("day"),
    "month": gettext_lazy("month"),
    "year": gettext_lazy("year"),
}


def empty(source: str = "people", shape: str = "list") -> dict[str, Any]:
    return {
        "version": VERSION,
        "source": source,
        "shape": shape,
        "saved_list": None,
        "filter": {"all": []},
        "columns": [],
        "groups": [],
        "summaries": [] if shape == "list" else [{"fn": "count", "field": "", "label": ""}],
        "totals": {"subtotals": False, "grand_total": True},
        "sort": [],
        "limit": None,
        "parameters": [],
        "as_of": None,
    }


def migrate(definition: Any) -> Any:
    """A definition in the current version of the format (each older version gets a step here when one changes)."""
    return definition


def dated_fields(catalogue: Catalogue, source_key: str) -> tuple[str, str]:
    """The source's in-force dates for an as-of date: its first ``dated`` field is where a row starts, the second (if
    any) where it ends (D-0152). Empty strings when the source has none."""
    found = [f.key for f in catalogue.source(source_key).fields if f.dated]
    return (found[0] if found else "", found[1] if len(found) > 1 else "")


def many_prefix(resolved: ResolvedField) -> tuple[str, ...] | None:
    """The relations up to the last one to several rows, or ``None`` when none is followed."""
    last = max((i for i, r in enumerate(resolved.relations) if r.many), default=None)
    return None if last is None else tuple(r.key for r in resolved.relations[: last + 1])


def _resolve(catalogue: Catalogue, source: str, path: Any) -> ResolvedField:
    try:
        return catalogue.resolve(source, str(path))
    except CatalogueError:
        raise DefinitionError(_("Unknown field %(field)s.") % {"field": path}) from None


def _label(value: Any) -> str:
    return str(value or "").strip()[:MAX_LABEL]


def _list(definition: dict, key: str, top: int, what: str) -> list:
    items = definition.get(key) or []
    if not isinstance(items, list) or not all(isinstance(i, dict) for i in items):
        raise DefinitionError(_("The report's %(what)s are not a list.") % {"what": what})
    if len(items) > top:
        raise DefinitionError(_("A report has at most %(count)s %(what)s.") % {"count": top, "what": what})
    return items


def normalize(definition: Any, *, catalogue: Catalogue | None = None) -> dict[str, Any]:
    """Check a definition against the catalogue; return it in canonical form, or raise ``DefinitionError``."""
    if catalogue is None:
        from open_ams.reporting import catalogue
    definition = migrate(definition)
    if not isinstance(definition, dict) or definition.get("version") != VERSION:
        raise DefinitionError(_("This report was made by a version this install does not know."))
    source = str(definition.get("source", ""))
    try:
        catalogue.source(source)
    except CatalogueError:
        raise DefinitionError(_("Choose what the report's rows are.")) from None
    shape = definition.get("shape")
    if shape not in SHAPES:
        raise DefinitionError(_("Choose a list or a summary report."))
    out: dict[str, Any] = {"version": VERSION, "source": source, "shape": shape}

    saved_list = definition.get("saved_list")
    if saved_list not in (None, ""):
        from open_ams.lists.models import SavedList

        try:
            found = SavedList.objects.filter(pk=int(saved_list)).values_list("source", flat=True).first()
        except TypeError, ValueError:
            found = None
        if found is None:
            raise DefinitionError(_("The saved list the report starts from is gone."))
        if found != source:
            raise DefinitionError(_("The saved list holds other rows than the report."))
        out["saved_list"] = int(saved_list)
    else:
        out["saved_list"] = None

    # Parameters first: the filter and the as-of date refer to them.
    raw_params = _list(definition, "parameters", MAX_PARAMETERS, _("parameters"))
    params: dict[str, dict] = {}
    for item in raw_params:
        key = str(item.get("key", "")).strip()
        if not key or not key.isidentifier() or len(key) > 40:
            raise DefinitionError(_("A parameter needs a short key of letters, digits and underscores."))
        if key in params:
            raise DefinitionError(_("Two parameters have the key %(key)s.") % {"key": key})
        if item.get("default") in (None, "", []):
            raise DefinitionError(_("Parameter %(key)s needs a default value.") % {"key": key})
        params[key] = {"key": key, "label": _label(item.get("label")) or key, "default": item["default"]}

    try:
        normalized = filters.normalize(
            {"version": filters.VERSION, "filter": definition.get("filter") or {"all": []}},
            source,
            catalogue=catalogue,
            params={k: p["default"] for k, p in params.items()},
        )
    except filters.FilterError as error:
        raise DefinitionError(str(error)) from None
    out["filter"] = normalized["filter"]
    _check_parameter_uses(catalogue, source, normalized, params, definition.get("as_of"))

    columns = []
    for item in _list(definition, "columns", MAX_COLUMNS, _("columns")):
        resolved = _resolve(catalogue, source, item.get("field"))
        if resolved.path not in {c["field"] for c in columns}:
            columns.append({"field": resolved.path, "label": _label(item.get("label"))})
    out["columns"] = columns
    if shape == "list" and not columns:
        raise DefinitionError(_("Choose at least one column."))

    groups = []
    for item in _list(definition, "groups", MAX_GROUPS, _("groupings")):
        resolved = _resolve(catalogue, source, item.get("field"))
        by = item.get("by") or "value"
        if by not in GROUPINGS:
            raise DefinitionError(_("Unknown grouping %(by)s.") % {"by": by})
        if by != "value" and resolved.type not in DATES:
            raise DefinitionError(_("Only a date can be grouped by day, month or year."))
        if by == "value" and not (resolved.field.groupable or resolved.type in {FieldType.CHOICE, FieldType.BOOLEAN}):
            raise DefinitionError(_("“%(field)s” cannot be grouped on.") % {"field": resolved.label})
        groups.append({"field": resolved.path, "by": by})
    out["groups"] = groups if shape == "summary" else []
    if shape == "summary" and not groups:
        raise DefinitionError(_("A summary report needs at least one grouping."))

    summaries = []
    for item in _list(definition, "summaries", MAX_SUMMARIES, _("summaries")):
        function = FUNCTIONS.get(str(item.get("fn", "")))
        if function is None:
            raise DefinitionError(_("Unknown summary %(fn)s.") % {"fn": item.get("fn")})
        path = ""
        if function.types is not None:
            resolved = _resolve(catalogue, source, item.get("field"))
            if resolved.type not in function.types:
                raise DefinitionError(
                    _("“%(field)s” cannot be summarized as “%(fn)s”.") % {"field": resolved.label, "fn": function.label}
                )
            path = resolved.path
        summaries.append({"fn": function.key, "field": path, "label": _label(item.get("label"))})
    out["summaries"] = summaries
    if shape == "summary" and not summaries:
        raise DefinitionError(_("A summary report needs at least one summary."))
    if shape == "summary":
        _check_relations(catalogue, source, groups, summaries)

    totals = definition.get("totals") if isinstance(definition.get("totals"), dict) else {}
    out["totals"] = {
        "subtotals": bool(totals.get("subtotals")) and shape == "summary" and len(groups) > 1,
        "grand_total": bool(totals.get("grand_total", True)),
    }

    sort = []
    sizes = {"column": len(columns) if shape == "list" else 0, "group": len(groups), "summary": len(summaries)}
    for item in _list(definition, "sort", MAX_SORT, _("sort keys")):
        by = item.get("by")
        try:
            index = int(item.get("index", -1))
        except TypeError, ValueError:
            index = -1
        if by not in sizes or not 0 <= index < sizes[by]:
            raise DefinitionError(_("The report sorts by something it does not show."))
        if shape == "list" and by == "summary":
            raise DefinitionError(_("A list report sorts by its columns."))
        sort.append({"by": by, "index": index, "desc": bool(item.get("desc"))})
    out["sort"] = sort

    limit = definition.get("limit")
    if limit in (None, ""):
        out["limit"] = None
    else:
        try:
            limit = int(limit)
        except TypeError, ValueError:
            raise DefinitionError(_("The row limit is a whole number.")) from None
        if not 1 <= limit <= MAX_LIMIT:
            raise DefinitionError(_("The row limit is from 1 to %(top)s.") % {"top": MAX_LIMIT})
        out["limit"] = limit

    as_of = definition.get("as_of")
    if as_of in (None, ""):
        out["as_of"] = None
    else:
        if not dated_fields(catalogue, source)[0]:
            raise DefinitionError(_("These rows keep no dates in force, so the report cannot be run as of a date."))
        if isinstance(as_of, dict) and set(as_of) == {"param"}:
            out["as_of"] = {"param": str(as_of["param"])}
        else:
            try:
                out["as_of"] = filters.check_date(as_of)
            except filters.FilterError as error:
                raise DefinitionError(str(error)) from None
    out["parameters"] = list(params.values())
    return out


def _check_parameter_uses(
    catalogue: Catalogue, source: str, normalized: dict, params: dict[str, dict], as_of: Any
) -> None:
    """Each parameter stands for one kind of value: a field's (from the conditions using it) or the as-of date."""
    for key, condition in filters.parameter_uses(normalized):
        param = params[key]
        op = filters.OPERATORS[condition["op"]]
        kind = (condition["field"], op.value == "list")
        if param.get("_use", kind) != kind and (
            catalogue.resolve(source, param["_use"][0]).type != catalogue.resolve(source, kind[0]).type
            or param["_use"][1] != kind[1]
        ):
            raise DefinitionError(_("Parameter %(key)s is used for different kinds of value.") % {"key": key})
        param.setdefault("_use", kind)
    if isinstance(as_of, dict) and set(as_of) == {"param"}:
        key = str(as_of["param"])
        if key not in params:
            raise DefinitionError(_("Unknown parameter %(key)s.") % {"key": key})
        if "_use" in params[key]:
            raise DefinitionError(_("The as-of parameter is used for nothing else."))
        try:
            params[key]["default"] = filters.check_date(params[key]["default"])
        except filters.FilterError as error:
            raise DefinitionError(str(error)) from None
        params[key]["_use"] = ("", False)
    for param in params.values():
        if "_use" not in param:
            raise DefinitionError(_("Parameter %(key)s is not used.") % {"key": param["key"]})
        field, many = param.pop("_use")
        param["field"], param["many"] = field, many
        if field:  # the default in canonical form: as a condition would hold it
            op = "in" if many else "eq" if catalogue.resolve(source, field).type not in DATES else "on"
            condition = {"field": field, "op": op, "value": param["default"]}
            checked = filters.normalize(
                {"version": filters.VERSION, "filter": {"all": [condition]}},
                source,
                catalogue=catalogue,
            )
            param["default"] = checked["filter"]["all"][0]["value"]


def _check_relations(catalogue: Catalogue, source: str, groups: list[dict], summaries: list[dict]) -> None:
    """Groups and summaries follow at most one relation to several rows, and a total or an average over the main rows
    is not mixed with one: each main row would count once per related row."""
    resolved = [catalogue.resolve(source, g["field"]) for g in groups]
    resolved += [catalogue.resolve(source, s["field"]) for s in summaries if s["field"]]
    prefixes = {many_prefix(r) for r in resolved} - {None}
    if len(prefixes) > 1:
        raise DefinitionError(_("Groupings and summaries may follow only one relation to several rows."))
    if prefixes:
        for summary in summaries:
            if summary["fn"] in {"sum", "avg"} and many_prefix(catalogue.resolve(source, summary["field"])) is None:
                raise DefinitionError(
                    _("A total or average of the main rows cannot be grouped by a relation to several rows.")
                )


def paths(definition: dict) -> list[str]:
    """Every field path a (normalized) definition uses, once each."""
    found: list[str] = []
    for path in [
        *filters.paths({"version": filters.VERSION, "filter": definition["filter"]}),
        *(c["field"] for c in definition["columns"]),
        *(g["field"] for g in definition["groups"]),
        *(s["field"] for s in definition["summaries"] if s["field"]),
        *(p["field"] for p in definition["parameters"] if p["field"]),
    ]:
        if path not in found:
            found.append(path)
    return found


def needed_paths(definition: dict) -> list[str]:
    """The paths a reader must be able to see to run the report at all: all but the columns of a list report
    (hidden columns are left out, as in saved lists)."""
    shown = {c["field"] for c in definition["columns"]}
    used = {g["field"] for g in definition["groups"]} | {s["field"] for s in definition["summaries"]}
    filtered = set(filters.paths({"version": filters.VERSION, "filter": definition["filter"]}))
    return [p for p in paths(definition) if p not in shown or p in used or p in filtered]


def parameter_values(definition: dict, given: dict[str, Any] | None = None) -> dict[str, Any]:
    """Each parameter's value: the one given (checked like its default) or the default."""
    given = given or {}
    values = {}
    for param in definition["parameters"]:
        value = given.get(param["key"])
        values[param["key"]] = param["default"] if value in (None, "", []) else value
    return values


def labels(items: Iterable[dict]) -> list[str]:
    return [i.get("label", "") for i in items]
