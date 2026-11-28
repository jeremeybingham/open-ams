# SPDX-License-Identifier: AGPL-3.0-or-later
"""The JSON layout of report and saved-list output, version 1 (D-0080, D-0173).

One layout for every report and saved list, staff exports and published reports alike::

    {
      "format": "open-ams.report", "version": 1,
      "meta": {"name": ..., "source": "memberships", "shape": "summary", "run": ..., "run_at": "...Z",
               "as_of": null, "parameters": {...}, "row_count": 12, "truncated": false, "time_zone": "..."},
      "columns": [{"key": "type", "label": "Type", "type": "choice", "role": "group", "choices": {...}}, ...],
      "rows": [{"type": "regular", "count": 4}, ...],
      "subtotals": [{"level": 1, "values": {...}}],      (summary reports only)
      "total": {...} or null                             (summary reports only)
    }

Rows are keyed by column key: a catalogue field path for a column (``person.given_name``), ``path:month`` (or
``:day``, ``:year``) for a grouping by date, and ``fn`` or ``fn:path`` for a summary (``count``, ``sum:amount``).
Field paths follow the catalogue's rules (D-0070): a renamed field keeps its old key working in definitions, but the
output shows the current key. Values: decimals and money as strings (never float, D-0021), dates as ``YYYY-MM-DD``,
times in UTC as ``YYYY-MM-DDTHH:MM:SSZ`` with the association's time zone named in ``meta.time_zone``, choices as
their codes (labels in the column's ``choices``).

NDJSON gives the same content one line at a time: first ``{"format", "version", "meta", "columns"}``, then one line
per row (``{"row": {...}}``), subtotal (``{"subtotal": {...}, "level": 1}``) and total (``{"total": {...}}``).
"""

import datetime
import json
from collections.abc import Iterable, Iterator
from decimal import Decimal
from typing import Any

from open_ams.reporting.catalogue import FieldType

FORMAT = "open-ams.report"
VERSION = 1
JSON_TYPE = "application/json"
NDJSON_TYPE = "application/x-ndjson"

_DECIMALS = (FieldType.DECIMAL, FieldType.MONEY)


def value(kind: str, item: Any) -> Any:
    """A value in the layout's form, from a database value or the encoded form kept in a stored result."""
    if item is None:
        return None
    if kind == FieldType.DATETIME:
        moment = datetime.datetime.fromisoformat(item) if isinstance(item, str) else item
        if isinstance(moment, datetime.datetime):
            if moment.tzinfo is not None:
                moment = moment.astimezone(datetime.UTC)
            return moment.replace(tzinfo=None).isoformat(timespec="seconds") + "Z"
    if isinstance(item, datetime.datetime):
        return item.astimezone(datetime.UTC).replace(tzinfo=None).isoformat(timespec="seconds") + "Z"
    if isinstance(item, datetime.date):
        return item.isoformat()
    if isinstance(item, Decimal):
        return str(item)
    if isinstance(item, float):
        return str(Decimal(repr(item))) if kind in _DECIMALS else item
    if kind in _DECIMALS and isinstance(item, int) and not isinstance(item, bool):
        return str(item)
    if item is None or isinstance(item, (bool, int, str)):
        return item
    return str(item)


def column(key: str, label: str, kind: str, *, role: str = "column", choices: dict | None = None) -> dict:
    found: dict[str, Any] = {"key": key, "label": str(label), "type": str(kind), "role": role}
    if choices:
        found["choices"] = {str(k): str(v) for k, v in choices.items()}
    return found


def unique_keys(keys: Iterable[str]) -> list[str]:
    """Keys made unique in order: a second ``count`` becomes ``count~2``."""
    seen: dict[str, int] = {}
    found = []
    for key in keys:
        seen[key] = seen.get(key, 0) + 1
        found.append(key if seen[key] == 1 else f"{key}~{seen[key]}")
    return found


def keyed(columns: list[dict], values: Iterable[Any]) -> dict:
    """A row's values keyed by column key, each in the layout's form."""
    return {c["key"]: value(c["type"], v) for c, v in zip(columns, values, strict=True)}


def head(meta: dict, columns: list[dict]) -> dict:
    return {"format": FORMAT, "version": VERSION, "meta": meta, "columns": columns}


def document(
    meta: dict,
    columns: list[dict],
    rows: list[dict],
    *,
    summary: bool = False,
    subtotals: list[dict] | None = None,
    total: dict | None = None,
) -> dict:
    found = {**head(meta, columns), "rows": rows}
    if summary:
        found["subtotals"] = subtotals or []
        found["total"] = total
    return found


def stream_document(meta: dict, columns: list[dict], rows: Iterable[dict]) -> Iterator[str]:
    """A list-shaped document written a piece at a time, for rows too many to hold at once."""
    opening = dumps(head(meta, columns))
    yield opening[:-1] + ',"rows":['
    for i, row in enumerate(rows):
        yield ("," if i else "") + dumps(row)
    yield "]}"


def dumps(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"))


def lines(meta: dict, columns: list[dict], items: Iterable[tuple[str, int, dict]]) -> Iterator[str]:
    """NDJSON lines: the head, then each ``(kind, level, values)`` (kind ``row``, ``subtotal`` or ``total``)."""
    yield dumps(head(meta, columns)) + "\n"
    for kind, level, values in items:
        line: dict[str, Any] = {kind: values}
        if kind == "subtotal":
            line["level"] = level
        yield dumps(line) + "\n"
