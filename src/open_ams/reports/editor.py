# SPDX-License-Identifier: AGPL-3.0-or-later
"""The report editor's form (D-0171): one page in steps, posted as plain fields and turned into a definition.

Like the list editor (``open_ams.lists.editor``, whose conditions and columns it reuses), it works without JavaScript:
buttons add a row and send the form back, and the page is drawn again from what was posted. ``reports/editor.js``
filters the field tree as you type and adds a field from it; htmx redraws the preview when anything changes.

Posted names, besides the list editor's: ``shape``, ``saved_list``; ``col-N-label``; ``grps`` and ``grp-N-field``,
``grp-N-by``, ``grp-N-remove``; ``sums`` and ``sum-N-fn``, ``sum-N-field``, ``sum-N-label``, ``sum-N-remove``;
``subtotals``, ``grand_total``; ``sorts`` and ``sort-N-key`` (``column:I``, ``group:I`` or ``summary:I``),
``sort-N-desc``, ``sort-N-remove``; ``limit``; ``params`` and ``param-N-key``, ``param-N-label``, ``param-N-default``,
``param-N-remove``; ``as_of``, ``as_of_relative``, ``as_of_arg``, ``as_of_param``. Buttons: ``add_grouping``,
``add_summary``, ``add_sort``, ``add_parameter`` and ``add:column:PATH``, ``add:grouping:PATH``, ``add:summary:PATH``,
``add:condition:PATH`` (from the field tree).
"""

import dataclasses
from dataclasses import dataclass
from typing import Any

from django.http import QueryDict

from open_ams.lists import editor as list_editor
from open_ams.reporting import filters
from open_ams.reports import definition as spec


@dataclass
class Grouping:
    field: str = ""
    by: str = "value"


@dataclass
class Summary:
    fn: str = "count"
    field: str = ""
    label: str = ""


@dataclass
class SortKey:
    key: str = ""  # "column:0", "group:1", "summary:0"
    desc: bool = False


@dataclass
class Parameter:
    key: str = ""
    label: str = ""
    default: str = ""


@dataclass
class State:
    shape: str = "list"
    saved_list: str = ""
    filter: list_editor.State = dataclasses.field(default_factory=list_editor.State)
    labels: list[str] = dataclasses.field(default_factory=list)  # one per filter.columns
    groups: list[Grouping] = dataclasses.field(default_factory=list)
    summaries: list[Summary] = dataclasses.field(default_factory=list)
    subtotals: bool = False
    grand_total: bool = True
    sort: list[SortKey] = dataclasses.field(default_factory=list)
    limit: str = ""
    parameters: list[Parameter] = dataclasses.field(default_factory=list)
    as_of: str = ""
    as_of_relative: str = ""
    as_of_arg: str = ""
    as_of_param: str = ""


def _count(post: QueryDict, name: str, top: int) -> int:
    try:
        return max(0, min(int(post.get(name, 0)), top))
    except ValueError:
        return 0


def from_post(post: QueryDict, source: str) -> State:
    state = State(
        shape="summary" if post.get("shape") == "summary" else "list",
        saved_list=post.get("saved_list", ""),
        filter=list_editor.from_post(post, source),
        subtotals=bool(post.get("subtotals")),
        grand_total=bool(post.get("grand_total")),
        limit=post.get("limit", "").strip(),
        as_of=post.get("as_of", ""),
        as_of_relative=post.get("as_of_relative", ""),
        as_of_arg=post.get("as_of_arg", ""),
        as_of_param=post.get("as_of_param", ""),
    )
    labels = {}
    for n in range(_count(post, "cols", 100)):
        path = post.get(f"col-{n}", "")
        if path and not post.get(f"col-{n}-remove"):
            labels.setdefault(path, post.get(f"col-{n}-label", "").strip())
    state.labels = [labels.get(p, "") for p in state.filter.columns]
    for n in range(_count(post, "grps", spec.MAX_GROUPS + 1)):
        if not post.get(f"grp-{n}-remove"):
            state.groups.append(Grouping(post.get(f"grp-{n}-field", ""), post.get(f"grp-{n}-by", "value")))
    for n in range(_count(post, "sums", spec.MAX_SUMMARIES + 1)):
        if not post.get(f"sum-{n}-remove"):
            state.summaries.append(
                Summary(
                    post.get(f"sum-{n}-fn", "count"), post.get(f"sum-{n}-field", ""), post.get(f"sum-{n}-label", "")
                )
            )
    for n in range(_count(post, "sorts", spec.MAX_SORT + 1)):
        if not post.get(f"sort-{n}-remove"):
            state.sort.append(SortKey(post.get(f"sort-{n}-key", ""), bool(post.get(f"sort-{n}-desc"))))
    for n in range(_count(post, "params", spec.MAX_PARAMETERS + 1)):
        if not post.get(f"param-{n}-remove"):
            state.parameters.append(
                Parameter(
                    post.get(f"param-{n}-key", "").strip(),
                    post.get(f"param-{n}-label", "").strip(),
                    post.get(f"param-{n}-default", "").strip(),
                )
            )
    return state


def _text(value: Any) -> str:
    if isinstance(value, list):
        return ", ".join(str(v) for v in value)
    if isinstance(value, dict):
        return str(value.get("relative", ""))
    return "" if value is None else str(value)


def from_definition(definition: dict) -> State:
    """The editor's state for a stored (normalized) definition."""
    state = State(
        shape=definition["shape"],
        saved_list=str(definition["saved_list"] or ""),
        filter=list_editor.from_definition(
            definition, [c["field"] for c in definition["columns"]], definition["source"]
        ),
        labels=[c["label"] for c in definition["columns"]],
        groups=[Grouping(g["field"], g["by"]) for g in definition["groups"]],
        summaries=[Summary(s["fn"], s["field"], s["label"]) for s in definition["summaries"]],
        subtotals=definition["totals"]["subtotals"],
        grand_total=definition["totals"]["grand_total"],
        sort=[SortKey(f"{s['by']}:{s['index']}", s["desc"]) for s in definition["sort"]],
        limit=str(definition["limit"] or ""),
        parameters=[Parameter(p["key"], p["label"], _text(p["default"])) for p in definition["parameters"]],
    )
    as_of = definition["as_of"]
    if isinstance(as_of, dict) and "param" in as_of:
        state.as_of_param = as_of["param"]
    elif isinstance(as_of, dict):
        state.as_of_relative, state.as_of_arg = as_of["relative"], str(as_of.get("arg") or "")
    elif as_of:
        state.as_of = as_of
    return state


def definition(state: State, source: str) -> dict[str, Any]:
    """The definition the state describes (not yet checked)."""
    filtered = list_editor.definition(state.filter)
    as_of: Any = None
    if state.as_of_param:
        as_of = {"param": state.as_of_param}
    elif state.as_of_relative:
        as_of = {"relative": state.as_of_relative, "arg": state.as_of_arg or None}
    elif state.as_of:
        as_of = state.as_of
    listed = {k for k, cond in filters.parameter_uses(filtered) if filters.OPERATORS[cond["op"]].value == "list"}
    parameters = []
    for param in state.parameters:
        default: Any = param.default
        if param.key in listed:
            default = [part.strip() for part in param.default.split(",") if part.strip()]
        parameters.append({"key": param.key, "label": param.label, "default": default})
    sort = []
    for key in state.sort:
        by, _sep, index = key.key.partition(":")
        sort.append({"by": by, "index": index, "desc": key.desc})
    return {
        "version": spec.VERSION,
        "source": source,
        "shape": state.shape,
        "saved_list": state.saved_list or None,
        "filter": filtered["filter"],
        "columns": [
            {"field": path, "label": label}
            for path, label in zip(state.filter.columns, state.labels + [""] * len(state.filter.columns), strict=False)
        ],
        "groups": [{"field": g.field, "by": g.by} for g in state.groups if g.field],
        "summaries": [{"fn": s.fn, "field": s.field, "label": s.label} for s in state.summaries if s.fn],
        "totals": {"subtotals": state.subtotals, "grand_total": state.grand_total},
        "sort": sort,
        "limit": state.limit or None,
        "parameters": parameters,
        "as_of": as_of,
    }


def apply_button(state: State, button: str, source: str) -> None:
    """What the add buttons do."""
    if button.startswith("add:"):
        _kind, _sep, rest = button.partition(":")
        target, _sep, path = rest.partition(":")
        if target == "column" and path not in state.filter.columns:
            state.filter.columns.append(path)
            state.labels.append("")
        elif target == "grouping" and len(state.groups) < spec.MAX_GROUPS:
            state.groups.append(Grouping(path))
            state.shape = "summary"
        elif target == "summary" and len(state.summaries) < spec.MAX_SUMMARIES:
            state.summaries.append(Summary("sum", path))
        elif target == "condition":
            resolved = list_editor._resolve(source, path)
            state.filter.conditions.append(list_editor.Condition(field=path, resolved=resolved))
        return
    if button == "add_grouping" and len(state.groups) < spec.MAX_GROUPS:
        state.groups.append(Grouping())
    elif button == "add_summary" and len(state.summaries) < spec.MAX_SUMMARIES:
        state.summaries.append(Summary())
    elif button == "add_sort" and len(state.sort) < spec.MAX_SORT:
        state.sort.append(SortKey())
    elif button == "add_parameter" and len(state.parameters) < spec.MAX_PARAMETERS:
        state.parameters.append(Parameter())
    else:
        before = len(state.filter.columns)
        list_editor.apply_button(state.filter, button)
        state.labels += [""] * (len(state.filter.columns) - before)
