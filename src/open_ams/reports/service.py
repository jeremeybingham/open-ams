# SPDX-License-Identifier: AGPL-3.0-or-later
"""Reports at work (D-0072, D-0106, D-0171): who sees which report, checking a definition, running it at once or as a
background job, the record of every run, exports, copies, favourites and the upgrade check.

Like saved lists, a report always reads with its reader's own permissions: shared reports show each reader what they
may see. Runs are logged with ids and counts only (D-0099); each export is also an access record.
"""

import csv
import datetime
import io
import json
import logging
from dataclasses import dataclass
from typing import Any

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.db import models, transaction
from django.db.models import Q
from django.http import HttpResponse
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify
from django.utils.translation import gettext as _

from open_ams import history
from open_ams.lists.models import Sharing
from open_ams.memberships.models import association_today
from open_ams.permissions import Subject, can, can_see, staff
from open_ams.reporting import CatalogueError, catalogue
from open_ams.reports import definition as spec
from open_ams.reports import engine
from open_ams.reports.engine import ReportRefused, Result
from open_ams.reports.models import Favourite, Output, Report, ReportRun, RunMode, RunState

log = logging.getLogger(__name__)

VIEW, ADD, CHANGE, DELETE = (f"reports.{a}_report" for a in ("view", "add", "change", "delete"))
EXPORT = "reports.export_report"
PAGE_SIZE = 100


def visible_reports(user: Any) -> models.QuerySet:
    """The reports a staff user may open: their own, those shared with all staff and those shared with their roles."""
    if not can(staff(user), VIEW):
        return Report.objects.none()
    shared = Q(sharing=Sharing.STAFF) | Q(sharing=Sharing.ROLES, roles__in=user.groups.all())
    ids = Report.objects.filter(Q(owner=user) | shared).values("pk")
    return Report.objects.filter(pk__in=ids).select_related("folder", "owner")


def may_change(user: Any, report: Report) -> bool:
    """Only the owner (or a superuser) changes or deletes a report; nobody changes a standard report (D-0174)."""
    if report.standard_key:
        return False
    return bool(user.is_superuser or report.owner_id == user.pk) and can(staff(user), CHANGE)


def check(subject: Subject, definition: Any) -> dict:
    """A definition checked for this subject, in canonical form; raises ``ValidationError``. Unlike a run, saving
    refuses every field the subject may not see, columns too: a report is made from what its maker sees."""
    try:
        normalized = spec.normalize(definition)
    except spec.DefinitionError as error:
        raise ValidationError(str(error)) from None
    source = catalogue.source(normalized["source"])
    if source.permission and not can(subject, source.permission):
        raise ValidationError(_("You may not make reports of these rows."))
    if any(not can_see(subject, normalized["source"], p) for p in spec.paths(normalized)):
        raise ValidationError(_("You may not use a field you cannot see."))
    if normalized["saved_list"] and subject.user is not None:
        from open_ams.lists.service import visible_lists

        if not visible_lists(subject.user).filter(pk=normalized["saved_list"]).exists():
            raise ValidationError(_("The saved list the report starts from is gone or not shared with you."))
    return normalized


# --- running ---


@dataclass
class Outcome:
    """What a run gave: the result at once, or a background run to wait for."""

    run: ReportRun
    result: Result | None = None
    prepared: engine.Prepared | None = None


def _record(
    report: Report | None, definition: dict, parameters: dict, user: Any, output: str, **fields: Any
) -> ReportRun:
    return ReportRun.objects.create(
        report=report,
        definition=definition,
        parameters=parameters,
        by=user if getattr(user, "pk", None) else None,
        output=output,
        **fields,
    )


def run(
    user: Any,
    definition: dict,
    parameters: dict[str, Any] | None = None,
    *,
    report: Report | None = None,
    output: str = Output.SCREEN,
    background_ok: bool = True,
    log_run: bool = True,
) -> Outcome:
    """Run a definition for a staff user. A small, quick report runs at once; one with more rows than
    ``REPORT_INLINE_ROWS`` or slower than ``REPORT_TIMEOUT`` is queued as a background job, and the user gets a
    "ready" message. Raises ``ReportRefused``. ``log_run=False`` is the editor's preview: nothing is recorded."""
    subject = staff(user)
    today = association_today()
    prepared = engine.prepare(subject, definition, parameters, today=today)
    values = engine.check_parameters(definition, parameters)
    started = timezone.now()
    try:
        result = engine.run(prepared, timeout=settings.REPORT_TIMEOUT, max_rows=settings.REPORT_INLINE_ROWS)
    except engine.TooBig, engine.TimedOut:
        if not background_ok:
            message = _("This report is too big to show here; run it to get it as a background job.")
            raise ReportRefused(message) from None
        queued = _record(report, definition, values, user, output, mode=RunMode.BACKGROUND, state=RunState.QUEUED)
        from open_ams.reports.tasks import run_report

        transaction.on_commit(lambda: run_report.defer(run_id=queued.pk))
        log.info("report queued", extra={"fields": {"report": report.pk if report else None, "run": queued.pk}})
        return Outcome(queued)
    if not log_run:
        return Outcome(ReportRun(definition=definition, state=RunState.DONE, rows=result.count), result, prepared)
    done = _record(
        report, definition, values, user, output,
        mode=RunMode.INLINE, state=RunState.DONE, rows=result.count, started_at=started, finished_at=timezone.now(),
    )  # fmt: skip
    log.info(
        "report run",
        extra={"fields": {"report": report.pk if report else None, "run": done.pk, "rows": result.count}},
    )
    return Outcome(done, result, prepared)


def run_in_background(run_id: int) -> None:
    """The background job: run with the longer timeout, keep the result in a file and tell the user it is ready."""
    item = ReportRun.objects.select_related("report", "by").filter(pk=run_id, state=RunState.QUEUED).first()
    if item is None:
        return
    item.state = RunState.RUNNING
    item.save(update_fields=["state"])
    try:
        if item.by is None or not item.by.is_active:
            raise ReportRefused(_("The person who asked for this report can no longer run it."))
        prepared = engine.prepare(staff(item.by), item.definition, item.parameters, today=association_today())
        result = engine.run(prepared, timeout=settings.REPORT_JOB_TIMEOUT, max_rows=settings.REPORT_MAX_ROWS)
    except (ReportRefused, engine.TooBig, engine.TimedOut) as error:
        message = {
            engine.TooBig: _("The report makes more than %(count)s rows; narrow its filter or set a row limit.")
            % {"count": settings.REPORT_MAX_ROWS},
            engine.TimedOut: _("The report took too long and was stopped; narrow its filter."),
        }.get(type(error), str(error))
        item.state, item.error, item.finished_at = RunState.FAILED, message[:300], timezone.now()
        item.save(update_fields=["state", "error", "finished_at"])
        log.warning("report run failed", extra={"fields": {"run": item.pk, "error": type(error).__name__}})
        return
    item.result.save("result.json.gz", ContentFile(result.dump()), save=False)
    item.state, item.rows, item.finished_at = RunState.DONE, result.count, timezone.now()
    item.save(update_fields=["result", "state", "rows", "finished_at"])
    log.info("report run", extra={"fields": {"report": item.report_id, "run": item.pk, "rows": result.count}})
    if item.by.email:
        from open_ams.notifications import send

        name = item.report.name if item.report else _("Report")
        url = settings.WAGTAILADMIN_BASE_URL + reverse("open_ams_reports:run", args=[item.pk])
        send("reports.ready", to=item.by.email, data={"report": name, "url": url})


def stored_result(item: ReportRun) -> Result | None:
    """A background run's kept result, or ``None`` when it is not done or no longer kept."""
    if item.state != RunState.DONE or not item.result:
        return None
    try:
        with item.result.open("rb") as file:
            return Result.load(file.read())
    except FileNotFoundError, OSError, ValueError:
        return None


def visible_runs(user: Any) -> models.QuerySet:
    """A user's own runs (a background result is for the person who asked for it)."""
    return ReportRun.objects.filter(by=user).select_related("report")


# --- exports ---


def _file_name(name: str, extension: str) -> str:
    return f"{slugify(name)[:60] or 'report'}-{association_today():%Y%m%d}.{extension}"


def _log_export(user: Any, report: Report | None, item: ReportRun, kind: str, result: Result) -> None:
    history.record_access(user, f"export_{kind}", obj=report, target=f"report-run:{item.pk}")
    log.info(
        "report exported",
        extra={"fields": {"report": getattr(report, "pk", None), "run": item.pk, "format": kind, "rows": result.count}},
    )


def export(user: Any, report: Report | None, item: ReportRun, result: Result, kind: str) -> HttpResponse:
    """The result as a CSV, Excel, PDF, JSON or NDJSON file; each export is an access record."""
    name = report.name if report else _("Report")
    if kind in (Output.JSON, Output.NDJSON):
        from open_ams.reporting import output as layout
        from open_ams.reports import output

        meta = output.meta(
            result, name=name, source=(item.definition or {}).get("source", ""),
            run=item.pk, run_at=item.finished_at, parameters=item.parameters, report=getattr(report, "pk", None),
        )  # fmt: skip
        if kind == Output.JSON:
            body, content_type = layout.dumps(output.document(result, meta)), layout.JSON_TYPE
        else:
            body, content_type = "".join(output.lines(result, meta)), layout.NDJSON_TYPE
    elif kind == Output.CSV:
        body, content_type = _csv(result), "text/csv; charset=utf-8"
    elif kind == Output.XLSX:
        body, content_type = _xlsx(result, name), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    elif kind == Output.PDF:
        body = _pdf(result, name, report.description if report else "", item.finished_at or item.started_at)
        content_type = "application/pdf"
    else:
        raise ValueError(kind)
    _log_export(user, report, item, kind, result)
    response = HttpResponse(body, content_type=content_type)
    response["Content-Disposition"] = f'attachment; filename="{_file_name(report.name if report else "", kind)}"'
    return response


def row_label(result: Result, row: engine.Row) -> str:
    if row.kind == "total":
        return _("Total")
    if row.kind == "subtotal":
        return _("Subtotal")
    return ""


def _csv(result: Result) -> str:
    from open_ams.lists.service import _plain, _text

    out = io.StringIO()
    writer = csv.writer(out)
    extra = result.shape == "summary"
    writer.writerow([*([""] if extra else []), *(h.label for h in result.headers)])
    for row in result.rows:
        typed = [_text(_plain(v)) for v in result.values(row)]
        writer.writerow([*([row_label(result, row)] if extra else []), *typed])
    return "﻿" + out.getvalue()  # a byte-order mark so spreadsheets read UTF-8


def _xlsx(result: Result, name: str) -> bytes:
    from openpyxl import Workbook
    from openpyxl.cell import WriteOnlyCell
    from openpyxl.styles import Font

    from open_ams.lists.service import _cell, _plain, _sheet_title

    book = Workbook(write_only=True)
    sheet = book.create_sheet(title=_sheet_title(name))
    bold = Font(bold=True)
    extra = result.shape == "summary"

    def cell(value: Any, header: engine.Header | None = None, strong: bool = False) -> WriteOnlyCell:
        item = WriteOnlyCell(sheet, value=_cell(value))
        if strong:
            item.font = bold
        if header is not None and header.number:
            item.number_format = "#,##0.00" if header.type != "integer" else "#,##0"
        elif header is not None and header.by == "month":
            item.number_format = "yyyy-mm"
        elif header is not None and header.by == "year":
            item.number_format = "yyyy"
        elif isinstance(value, datetime.datetime):
            item.number_format = "yyyy-mm-dd hh:mm"
        elif isinstance(value, datetime.date):
            item.number_format = "yyyy-mm-dd"
        return item

    sheet.append([*([cell("", strong=True)] if extra else []), *(cell(h.label, strong=True) for h in result.headers)])
    for row in result.rows:
        strong = row.kind != "row"
        values = [_plain(v) for v in result.values(row)]
        values = [h.choices.get(str(v), v) if h.choices else v for h, v in zip(result.headers, values, strict=True)]
        sheet.append([
            *([cell(row_label(result, row), strong=strong)] if extra else []),
            *(cell(v, h, strong) for h, v in zip(result.headers, values, strict=True)),
        ])  # fmt: skip
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


def table(result: Result, rows: list[engine.Row] | None = None) -> list[dict]:
    """Rows as the screen and the PDF show them. A summary's subtotal or total row says so in the first grouping
    column it leaves empty (#159), so the table needs no column of its own for that word."""
    shown = []
    for row in result.rows if rows is None else rows:
        cells = [
            {"text": engine.show(h, v), "number": h.number} for h, v in zip(result.headers, row.cells, strict=True)
        ]
        label = row_label(result, row)
        if result.shape == "summary" and label:
            empty = next((i for i in range(result.group_count) if row.cells[i] is None), None)
            if empty is not None:
                cells[empty] = {"text": label, "number": False, "label": True}
        shown.append({
            "kind": row.kind,
            "label": label,
            "level": row.level,
            "drill_json": json.dumps(row.drill) if row.drill is not None else "",
            "cells": cells,
        })  # fmt: skip
    return shown


def _pdf(result: Result, title: str, description: str, made_at: datetime.datetime | None) -> bytes:
    from open_ams.documents.service import association_name, render_pdf

    return render_pdf(
        "reports/pdf/report.html",
        {
            "association_name": association_name(),
            "title": title,
            "description": description,
            "made_at": made_at or timezone.now(),
            "headers": result.headers,
            "rows": table(result),
            "count": result.count,
            "truncated": result.truncated,
        },
    )


# --- copies, favourites and the upgrade check ---


def copy(user: Any, report: Report) -> Report:
    """A private copy of a report for ``user``, to change as their own. A standard report's copy goes in no folder:
    the standard reports' folder holds only them."""
    with transaction.atomic():
        made = Report.objects.create(
            name=_("Copy of %(name)s") % {"name": report.name},
            description=report.description,
            folder=None if report.standard_key else report.folder,
            definition=report.definition,
            sharing=Sharing.PRIVATE,
            owner=user,
            copied_from=report,
            problem=report.problem,
        )
    return made


def toggle_favourite(user: Any, report: Report) -> bool:
    """Mark or unmark a report as a favourite; returns whether it now is one."""
    deleted, _counts = Favourite.objects.filter(user=user, report=report).delete()
    if deleted:
        return False
    Favourite.objects.create(user=user, report=report)
    return True


def favourite_ids(user: Any) -> set[int]:
    return set(Favourite.objects.filter(user=user).values_list("report_id", flat=True))


def problem_of(definition: Any) -> str:
    """Why a definition no longer fits this install (an upgrade or a layer turned off), or ``""``."""
    try:
        spec.normalize(definition)
    except spec.DefinitionError as error:
        return str(error)[:500]
    except CatalogueError, KeyError, TypeError, ValueError:
        return _("The definition cannot be read.")
    return ""


def check_all() -> list[Report]:
    """Check every report against the catalogue, keep each one's problem (or clear it) and return those with one."""
    found = []
    for report in Report.objects.all():
        problem = problem_of(report.definition)
        if problem != report.problem:
            Report.objects.filter(pk=report.pk).update(problem=problem)
            report.problem = problem
        if problem:
            found.append(report)
    return found


def prune_results(now: datetime.datetime | None = None) -> int:
    """Delete background results kept longer than ``REPORT_KEEP_DAYS`` (the run records stay)."""
    cutoff = (now or timezone.now()) - datetime.timedelta(days=settings.REPORT_KEEP_DAYS)
    count = 0
    for item in ReportRun.objects.filter(finished_at__lt=cutoff).exclude(result=""):
        item.result.delete(save=False)
        ReportRun.objects.filter(pk=item.pk).update(result="")
        count += 1
    return count
