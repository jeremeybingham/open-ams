# SPDX-License-Identifier: AGPL-3.0-or-later
"""Saved lists at work (D-0071, D-0106, D-0170): who sees which list, checking a definition, the rows and the table a
reader gets, static snapshots and exports.

Everything reads with the reader's own permissions: the rows are ``scoped`` rows of the source, a filter on a field
the reader may not see is refused (``ListRefused``: it would tell them something about the field), and columns they
may not see are left out. A shared list therefore shows each reader what they may see, never what its owner saw.
"""

import csv
import datetime
import io
import logging
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.db.models import Q, StringAgg, TextField, Value
from django.db.models.functions import Cast
from django.http import HttpResponse, StreamingHttpResponse
from django.utils import formats, timezone
from django.utils.translation import gettext as _

from open_ams import history
from open_ams.lists.models import SavedList, SavedListRow, Sharing
from open_ams.memberships.models import association_today
from open_ams.permissions import Subject, can, can_see, scoped, staff
from open_ams.reporting import CatalogueError, FieldType, ResolvedField, catalogue, filters
from open_ams.reporting import output as layout

log = logging.getLogger(__name__)

VIEW, ADD, CHANGE, DELETE = (f"lists.{a}_savedlist" for a in ("view", "add", "change", "delete"))
EXPORT = "lists.export_savedlist"
MAX_COLUMNS = 30
PAGE_SIZE = 50


class ListRefused(Exception):
    """The reader may not run this list (a filter field they may not see, a source they may not use)."""


def visible_lists(user: Any) -> models.QuerySet:
    """The lists a staff user may open: their own, those shared with all staff and those shared with their roles."""
    if not can(staff(user), VIEW):
        return SavedList.objects.none()
    shared = Q(sharing=Sharing.STAFF) | Q(sharing=Sharing.ROLES, roles__in=user.groups.all())
    ids = SavedList.objects.filter(Q(owner=user) | shared).values("pk")
    return SavedList.objects.filter(pk__in=ids).select_related("folder", "owner")


def may_change(user: Any, saved_list: SavedList) -> bool:
    return bool(user.is_superuser or saved_list.owner_id == user.pk) and can(staff(user), CHANGE)


def sources_for(subject: Subject) -> list[tuple[str, str]]:
    """The sources a staff member may start a list from: those whose permission they hold."""
    return [(s.key, str(s.label)) for s in catalogue.sources() if not s.permission or can(subject, s.permission)]


def field_paths(subject: Subject, source_key: str, *, depth: int = 1) -> list[ResolvedField]:
    """The fields (across up to ``depth`` relations) the subject may see from a source, for the editor."""
    found = []
    for path in catalogue.paths(source_key, depth=depth):
        try:
            if can_see(subject, source_key, path):
                found.append(catalogue.resolve(source_key, path))
        except CatalogueError:
            continue
    return found


def check(subject: Subject, source_key: str, definition: Any, columns: Iterable[str]) -> tuple[dict, list[str]]:
    """A definition and columns checked for this subject, in canonical form; raises ``ValidationError``."""
    try:
        source = catalogue.source(source_key)
    except CatalogueError:
        raise ValidationError(_("Choose what the list holds.")) from None
    if source.permission and not can(subject, source.permission):
        raise ValidationError(_("You may not make lists of these rows."))
    try:
        definition = filters.normalize(definition, source_key)
    except filters.FilterError as error:
        raise ValidationError(str(error)) from None
    hidden = [p for p in filters.paths(definition) if not can_see(subject, source_key, p)]
    if hidden:
        raise ValidationError(_("You may not filter on a field you cannot see."))
    canonical: list[str] = []
    for path in columns:
        try:
            resolved = catalogue.resolve(source_key, path)
        except CatalogueError:
            raise ValidationError(_("Unknown column %(path)s.") % {"path": path}) from None
        if not can_see(subject, source_key, resolved.path):
            raise ValidationError(_("You may not show a field you cannot see."))
        if resolved.path not in canonical:
            canonical.append(resolved.path)
    if not canonical:
        raise ValidationError(_("Choose at least one column."))
    if len(canonical) > MAX_COLUMNS:
        raise ValidationError(_("A list shows at most %(count)s columns.") % {"count": MAX_COLUMNS})
    return definition, canonical


def _filtered(subject: Subject, source_key: str, definition: dict) -> models.QuerySet:
    source = catalogue.source(source_key)
    if source.permission and not can(subject, source.permission):
        raise ListRefused(_("You may not see these rows."))
    try:
        definition = filters.normalize(definition, source_key)
    except filters.FilterError as error:
        raise ListRefused(str(error)) from None
    if any(not can_see(subject, source_key, p) for p in filters.paths(definition)):
        raise ListRefused(_("This list filters on a field you may not see, so it shows you no rows."))
    rows = scoped(subject, source_key)
    try:
        return filters.apply(rows, source_key, definition, today=association_today())
    except filters.FilterError as error:  # a relative date whose rule or type is gone
        raise ListRefused(str(error)) from None


def rows(subject: Subject, saved_list: SavedList) -> models.QuerySet:
    """The rows the subject gets from a list: its filter now (dynamic) or its kept rows (static), within their scope."""
    if saved_list.static:
        source = catalogue.source(saved_list.source)
        if source.permission and not can(subject, source.permission):
            raise ListRefused(_("You may not see these rows."))
        kept = SavedListRow.objects.filter(saved_list=saved_list).values("row_pk")
        return scoped(subject, saved_list.source).filter(pk__in=kept)
    return _filtered(subject, saved_list.source, saved_list.definition)


def preview(subject: Subject, source_key: str, definition: dict) -> models.QuerySet:
    """The rows a definition finds for the subject, before it is saved."""
    return _filtered(subject, source_key, definition)


def take_snapshot(subject: Subject, saved_list: SavedList) -> int:
    """Keep the rows the list's filter finds for the subject now, replacing any kept before."""
    found = list(_filtered(subject, saved_list.source, saved_list.definition).values_list("pk", flat=True))
    with transaction.atomic():
        SavedListRow.objects.filter(saved_list=saved_list).delete()
        SavedListRow.objects.bulk_create([SavedListRow(saved_list=saved_list, row_pk=pk) for pk in found])
        saved_list.snapshot_at = timezone.now()
        saved_list.save(update_fields=["snapshot_at"])
    log.info("static list rows taken", extra={"fields": {"list": saved_list.pk, "rows": len(found)}})
    return len(found)


# --- the table ---


@dataclass(frozen=True)
class Column:
    path: str
    label: str
    resolved: ResolvedField


def columns(subject: Subject, source_key: str, paths: Iterable[str]) -> list[Column]:
    """The list's columns the subject may see, in order."""
    found = []
    for path in paths:
        try:
            resolved = catalogue.resolve(source_key, path)
        except CatalogueError:
            continue  # a field a layer no longer offers
        if can_see(subject, source_key, resolved.path):
            label = " / ".join([*(str(r.label or r.key) for r in resolved.relations), str(resolved.label)])
            found.append(Column(resolved.path, label, resolved))
    return found


def _expression(column: Column) -> Any:
    if column.resolved.many:  # several related rows: one cell with their distinct values
        return StringAgg(Cast(column.resolved.expression(), TextField()), delimiter=Value(", "), distinct=True)
    return column.resolved.expression()


def values(queryset: models.QuerySet, cols: list[Column]) -> models.QuerySet:
    """Rows as tuples: the primary key, then one value per column."""
    names = {f"_col_{i}": _expression(c) for i, c in enumerate(cols)}
    single = [f"_col_{i}" for i, c in enumerate(cols) if not c.resolved.many]
    return queryset.annotate(**names).values_list("pk", *names).order_by(*single[:1], "pk")


def show(column: Column, value: Any) -> str:
    """A value as the screen shows it."""
    if value is None or value == "":
        return ""
    kind = column.resolved.type
    if kind is FieldType.CHOICE and column.resolved.choices and not column.resolved.many:
        return str(dict(column.resolved.choices).get(value, value))
    if kind is FieldType.BOOLEAN and isinstance(value, bool):
        return _("Yes") if value else _("No")
    if isinstance(value, datetime.datetime):
        return formats.date_format(value.astimezone(ZoneInfo(settings.ASSOCIATION_TIME_ZONE)), "SHORT_DATETIME_FORMAT")
    if isinstance(value, datetime.date):
        return formats.date_format(value, "SHORT_DATE_FORMAT")
    if isinstance(value, Decimal):
        return formats.number_format(value, 2 if kind is FieldType.MONEY else None, use_l10n=True)
    return str(value)


def _plain(value: Any) -> Any:
    """A value for a spreadsheet: dates and numbers stay typed, date-times in the association's time zone."""
    if isinstance(value, datetime.datetime):
        return value.astimezone(ZoneInfo(settings.ASSOCIATION_TIME_ZONE)).replace(tzinfo=None)
    if isinstance(value, (bool, int, Decimal, datetime.date)) or value is None:
        return value
    return str(value)


def _log_export(user: Any, saved_list: SavedList, kind: str, count: int) -> None:
    history.record_access(user, f"export_{kind}", obj=saved_list, target=f"list:{saved_list.pk}")
    log.info("saved list exported", extra={"fields": {"list": saved_list.pk, "format": kind, "rows": count}})


def _file_name(saved_list: SavedList, extension: str) -> str:
    return f"list-{saved_list.pk}-{association_today():%Y%m%d}.{extension}"


class _Echo:
    def write(self, value: str) -> str:
        return value


def export_csv(user: Any, subject: Subject, saved_list: SavedList) -> StreamingHttpResponse:
    cols = columns(subject, saved_list.source, saved_list.columns)
    queryset = values(rows(subject, saved_list), cols)
    _log_export(user, saved_list, "csv", queryset.count())
    writer = csv.writer(_Echo())

    def lines() -> Iterator[str]:
        yield "﻿" + writer.writerow([c.label for c in cols])  # a byte-order mark so spreadsheets read UTF-8
        for row in queryset.iterator(chunk_size=2000):
            yield writer.writerow([_text(v) for v in _plain_row(row[1:])])

    response = StreamingHttpResponse(lines(), content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{_file_name(saved_list, "csv")}"'
    return response


def _plain_row(row: Iterable[Any]) -> list[Any]:
    return [_plain(v) for v in row]


def _text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, datetime.datetime):
        return value.isoformat(sep=" ", timespec="minutes")
    text = str(value)
    return "'" + text if text[:1] in ("=", "+", "-", "@") and not _number(text) else text  # no formulas


def _number(text: str) -> bool:
    try:
        Decimal(text)
    except ArithmeticError, ValueError:
        return False
    return True


def export_xlsx(user: Any, subject: Subject, saved_list: SavedList) -> HttpResponse:
    from openpyxl import Workbook
    from openpyxl.cell import WriteOnlyCell
    from openpyxl.styles import Font

    cols = columns(subject, saved_list.source, saved_list.columns)
    queryset = values(rows(subject, saved_list), cols)
    book = Workbook(write_only=True)
    sheet = book.create_sheet(title=_sheet_title(saved_list.name))
    header = []
    for col in cols:
        cell = WriteOnlyCell(sheet, value=col.label)
        cell.font = Font(bold=True)
        header.append(cell)
    sheet.append(header)
    count = 0
    for row in queryset.iterator(chunk_size=2000):
        sheet.append([_cell(v) for v in _plain_row(row[1:])])
        count += 1
    _log_export(user, saved_list, "xlsx", count)
    out = io.BytesIO()
    book.save(out)
    response = HttpResponse(
        out.getvalue(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    response["Content-Disposition"] = f'attachment; filename="{_file_name(saved_list, "xlsx")}"'
    return response


def layout_columns(cols: list[Column]) -> list[dict]:
    """The list's columns in the JSON layout (``open_ams.reporting.output``); a field with several values is text."""
    found = []
    for col in cols:
        resolved = col.resolved
        kind = FieldType.TEXT if resolved.many else resolved.type
        choices = dict(resolved.choices) if resolved.type is FieldType.CHOICE and not resolved.many else None
        found.append(layout.column(col.path, col.label, kind, choices=choices))
    return found


def export_json(user: Any, subject: Subject, saved_list: SavedList, kind: str) -> StreamingHttpResponse:
    """The list in the JSON layout (``json``: one document; ``ndjson``: one line per row), streamed."""
    cols = columns(subject, saved_list.source, saved_list.columns)
    queryset = values(rows(subject, saved_list), cols)
    count = queryset.count()
    _log_export(user, saved_list, kind, count)
    described = layout_columns(cols)
    meta = {
        "name": saved_list.name,
        "source": saved_list.source,
        "shape": "list",
        "saved_list": saved_list.pk,
        "definition_version": 1,
        "run": None,
        "run_at": layout.value(FieldType.DATETIME, timezone.now()),
        "as_of": None,
        "parameters": {},
        "row_count": count,
        "truncated": False,
        "time_zone": settings.ASSOCIATION_TIME_ZONE,
    }

    def items() -> Iterator[tuple[str, int, dict]]:
        for row in queryset.iterator(chunk_size=2000):
            yield "row", 0, layout.keyed(described, row[1:])

    if kind == "ndjson":
        body, content_type = layout.lines(meta, described, items()), layout.NDJSON_TYPE
    else:
        body, content_type = layout.stream_document(meta, described, (v for _k, _l, v in items())), layout.JSON_TYPE
    response = StreamingHttpResponse(body, content_type=content_type)
    response["Content-Disposition"] = f'attachment; filename="{_file_name(saved_list, kind)}"'
    return response


def _cell(value: Any) -> Any:
    if isinstance(value, str) and value[:1] == "=":
        return "'" + value  # text, never a formula
    return value


def _sheet_title(name: str) -> str:
    cleaned = "".join(c for c in name if c not in "[]:*?/\\").strip()
    return (cleaned or "List")[:31]
