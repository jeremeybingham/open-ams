# SPDX-License-Identifier: AGPL-3.0-or-later
"""The list editor's form (D-0170): conditions and columns posted as plain fields, turned into a filter definition.

The screen works without JavaScript: buttons add a condition, a group or a column and send the form back, and the
page is drawn again from what was posted. ``editor.js`` only sends the form again when a field or operator changes,
so the operators and value inputs follow the field's type. One level of groups is offered: the top-level conditions
and groups each holding their own "all" or "any".

Posted names: ``match``; ``groups`` (how many); ``group-K-match``; ``conds`` (how many) and ``cond-N-group``,
``cond-N-field``, ``cond-N-op``, ``cond-N-value`` (several for a choice list), ``cond-N-value2``,
``cond-N-relative``, ``cond-N-arg``, ``cond-N-param`` (reports only), ``cond-N-remove``; ``cols`` and ``col-N``,
``col-N-remove``.
"""

import dataclasses
from dataclasses import dataclass
from typing import Any

from django.http import QueryDict

from open_ams.reporting import CatalogueError, FieldType, ResolvedField, catalogue, filters

_DATES = {FieldType.DATE, FieldType.DATETIME}


@dataclass
class Condition:
    group: int = 0
    field: str = ""
    op: str = ""
    value: list[str] = dataclasses.field(default_factory=list)
    value2: str = ""
    relative: str = ""
    arg: str = ""
    param: str = ""  # a report's run-time parameter instead of a value (D-0171); lists have none
    resolved: ResolvedField | None = None

    @property
    def first(self) -> str:
        return self.value[0] if self.value else ""


@dataclass
class State:
    match: str = "all"
    group_matches: list[str] = dataclasses.field(default_factory=lambda: ["all"])  # index 0 is the top level
    conditions: list[Condition] = dataclasses.field(default_factory=list)
    columns: list[str] = dataclasses.field(default_factory=list)


def _resolve(source: str, path: str) -> ResolvedField | None:
    try:
        return catalogue.resolve(source, path)
    except CatalogueError:
        return None


def from_post(post: QueryDict, source: str) -> State:
    def number(name: str, top: int) -> int:
        try:
            return max(0, min(int(post.get(name, 0)), top))
        except ValueError:
            return 0

    state = State(match="any" if post.get("match") == "any" else "all")
    state.group_matches = ["all"] + [
        "any" if post.get(f"group-{k}-match") == "any" else "all" for k in range(1, number("groups", 20) + 1)
    ]
    for n in range(number("conds", filters.MAX_CONDITIONS)):
        if post.get(f"cond-{n}-remove"):
            continue
        group = number(f"cond-{n}-group", len(state.group_matches) - 1)
        cond = Condition(
            group=group,
            field=post.get(f"cond-{n}-field", ""),
            op=post.get(f"cond-{n}-op", ""),
            value=[v for v in post.getlist(f"cond-{n}-value") if v != ""],
            value2=post.get(f"cond-{n}-value2", ""),
            relative=post.get(f"cond-{n}-relative", ""),
            arg=post.get(f"cond-{n}-arg", ""),
            param=post.get(f"cond-{n}-param", ""),
        )
        cond.resolved = _resolve(source, cond.field) if cond.field else None
        state.conditions.append(cond)
    for n in range(number("cols", 100)):
        path = post.get(f"col-{n}", "")
        if path and not post.get(f"col-{n}-remove") and path not in state.columns:
            state.columns.append(path)
    return state


def from_definition(definition: dict, columns: list[str], source: str) -> State:
    """The editor's state for a stored (normalized) definition; deeper groups are flattened into their parent."""
    root = definition.get("filter", {"all": []})
    kind, items = next(iter(root.items()))
    state = State(match=kind, columns=list(columns))

    def add(item: dict, group: int) -> None:
        if "field" not in item:
            for inner in next(iter(item.values())):
                add(inner, group)
            return
        cond = Condition(group=group, field=item["field"], op=item["op"])
        value = item.get("value")
        if isinstance(value, dict) and "param" in value:
            cond.param = str(value["param"])
        elif isinstance(value, dict):
            cond.relative, cond.arg = value["relative"], str(value.get("arg") or "")
        elif item["op"] == "between":
            cond.value, cond.value2 = [str(value[0])], str(value[1])
        elif isinstance(value, list):
            cond.value = [str(v) for v in value]
        elif value is not None:
            cond.value = [str(value)]
        cond.resolved = _resolve(source, cond.field)
        state.conditions.append(cond)

    for item in items:
        if "field" in item:
            add(item, 0)
        else:
            state.group_matches.append(next(iter(item)))
            add(item, len(state.group_matches) - 1)
    return state


def _value(cond: Condition) -> Any:
    op = filters.OPERATORS.get(cond.op)
    if op is None or op.value == "none":
        return None
    if cond.param and op.value in {"one", "list"}:
        return {"param": cond.param}
    if op.value == "two":
        return [cond.first, cond.value2]
    if op.value == "list":
        if cond.resolved is not None and cond.resolved.type is FieldType.CHOICE:
            return cond.value
        return [part.strip() for part in cond.first.split(",") if part.strip()]
    if cond.relative and cond.resolved is not None and cond.resolved.type in _DATES:
        return {"relative": cond.relative, "arg": cond.arg or None}
    return cond.first


def definition(state: State) -> dict:
    """The filter definition the state describes (not yet checked)."""
    groups: list[list[dict]] = [[] for _ in state.group_matches]
    for cond in state.conditions:
        if not cond.field:
            continue
        item: dict[str, Any] = {"field": cond.field, "op": cond.op}
        value = _value(cond)
        if value is not None:
            item["value"] = value
        groups[cond.group].append(item)
    top: list[dict] = list(groups[0])
    top += [{state.group_matches[k]: items} for k, items in enumerate(groups) if k and items]
    return {"version": filters.VERSION, "filter": {state.match: top}}


def apply_button(state: State, button: str) -> None:
    """What the add buttons do."""
    if button.startswith("add_condition:"):
        try:
            group = min(max(int(button.split(":", 1)[1]), 0), len(state.group_matches) - 1)
        except ValueError:
            group = 0
        state.conditions.append(Condition(group=group))
    elif button == "add_group" and len(state.group_matches) < 20:
        state.group_matches.append("any")
        state.conditions.append(Condition(group=len(state.group_matches) - 1))
    elif button == "add_column":
        state.columns.append("")
