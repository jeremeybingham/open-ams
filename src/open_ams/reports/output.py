# SPDX-License-Identifier: AGPL-3.0-or-later
"""Report and saved-list results in the JSON layout (D-0080, D-0173; the layout is in ``open_ams.reporting.output``),
and a saved list's rows as a report ``Result`` so a published list is stored and served like a report.
"""

import datetime
from collections.abc import Iterator
from typing import Any

from django.conf import settings
from django.db import OperationalError, transaction

from open_ams.lists import service as lists
from open_ams.lists.models import SavedList
from open_ams.permissions import Subject
from open_ams.reporting import FieldType
from open_ams.reporting import output as layout
from open_ams.reports import engine
from open_ams.reports.engine import Header, Result, Row


def columns(result: Result) -> list[dict]:
    keys = layout.unique_keys(h.key or f"column_{i}" for i, h in enumerate(result.headers))
    return [
        layout.column(key, h.label, h.type, role=h.role, choices=h.choices)
        for key, h in zip(keys, result.headers, strict=True)
    ]


def meta(
    result: Result,
    *,
    name: str,
    source: str,
    run: Any,
    run_at: datetime.datetime | None,
    parameters: dict | None = None,
    as_of: Any = None,
    **extra: Any,
) -> dict:
    """The ``meta`` block. ``extra`` adds identifiers such as ``report``, ``saved_list`` or ``publication``."""
    return {
        "name": name,
        "source": source,
        "shape": result.shape,
        **extra,
        "definition_version": 1,
        "run": str(run) if run is not None else None,
        "run_at": layout.value(FieldType.DATETIME, run_at),
        "as_of": as_of if not isinstance(as_of, dict) else None,
        "parameters": parameters or {},
        "row_count": result.count,
        "truncated": result.truncated,
        "time_zone": settings.ASSOCIATION_TIME_ZONE,
    }


def _items(result: Result, cols: list[dict]) -> Iterator[tuple[str, int, dict]]:
    for row in result.rows:
        if row.kind == "total" and result.shape == "list":
            continue  # "12 rows": the count is in meta.row_count
        yield row.kind, row.level, layout.keyed(cols, row.cells)


def document(result: Result, meta_block: dict) -> dict:
    cols = columns(result)
    rows, subtotals, total = [], [], None
    for kind, level, values in _items(result, cols):
        if kind == "row":
            rows.append(values)
        elif kind == "subtotal":
            subtotals.append({"level": level, "values": values})
        else:
            total = values
    return layout.document(meta_block, cols, rows, summary=result.shape == "summary", subtotals=subtotals, total=total)


def lines(result: Result, meta_block: dict) -> Iterator[str]:
    cols = columns(result)
    return layout.lines(meta_block, cols, _items(result, cols))


# --- a saved list as a result ---


def list_result(subject: Subject, saved_list: SavedList, *, timeout: float | None, max_rows: int) -> Result:
    """A saved list's rows for a subject, as a list-shaped ``Result`` with its columns. Raises
    ``lists.ListRefused``, ``engine.TooBig`` and ``engine.TimedOut`` like a report run."""
    cols = lists.columns(subject, saved_list.source, saved_list.columns)
    headers = []
    for col in cols:
        resolved = col.resolved
        if resolved.many:
            headers.append(Header(col.label, FieldType.TEXT, key=col.path))
            continue
        choices = {str(k): str(v) for k, v in resolved.choices} if resolved.type is FieldType.CHOICE else {}
        number = resolved.type in (FieldType.INTEGER, FieldType.DECIMAL, FieldType.MONEY)
        headers.append(Header(col.label, resolved.type, choices, number=number, key=col.path))
    try:
        with transaction.atomic():
            engine._timeout(timeout)
            queryset = lists.rows(subject, saved_list)
            count = queryset.count()
            if count > max_rows:
                raise engine.TooBig
            rows = [Row("row", [engine.encode(v) for v in values[1:]]) for values in lists.values(queryset, cols)]
    except OperationalError as error:
        if engine._cancelled(error):
            raise engine.TimedOut from None
        raise
    return Result("list", headers, rows, count)


def hidden_list_columns(subject: Subject, saved_list: SavedList) -> int:
    """How many of a list's columns the subject may not see."""
    return len(saved_list.columns) - len(lists.columns(subject, saved_list.source, saved_list.columns))
