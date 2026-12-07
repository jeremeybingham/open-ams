# SPDX-License-Identifier: AGPL-3.0-or-later
"""The import steps (D-0032, D-0136): upload, map, test run, import, report.

Every step takes the acting subject (``staff(user)``) and checks it through the permission service. The test run and
the import run as background jobs (``tasks.py``); ``test_run`` and ``run_import`` below are their bodies, which tests
and the ``import_file`` command call directly.
"""

import csv
import logging
from collections import Counter
from collections.abc import Iterable
from typing import IO, Any

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import DatabaseError, transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from open_ams import history, permissions
from open_ams.imports import registry
from open_ams.imports.files import read
from open_ams.imports.models import ImportMapping, ImportRow, ImportRun
from open_ams.imports.registry import Action, Mapping
from open_ams.permissions import Subject, staff

logger = logging.getLogger(__name__)

IMPORT = "imports.add_importrun"
VIEW = "imports.view_importrun"
SAVE_MAPPING = "imports.add_importmapping"
CHUNK = 500  # rows per transaction in an import, so a long import does not hold locks for its whole length

Status = ImportRun.Status


def _require(subject: Subject, permission: str) -> None:
    if not permissions.can(subject, permission):
        raise PermissionDenied(permission)


def _user(subject: Subject) -> Any:
    user = subject.user
    return user if user is not None and user.is_authenticated else None


# --- upload and mapping ---


def upload(file: IO[bytes], filename: str, *, importer: str, by: Subject) -> ImportRun:
    """Read ``file`` and keep its rows as a new run. Nothing is imported yet."""
    _require(by, IMPORT)
    registry.importer(importer)  # LookupError for an unknown importer
    headers, rows = read(file, filename)
    with transaction.atomic():
        run = ImportRun.objects.create(
            importer=importer,
            filename=filename[-255:],
            headers=headers,
            row_count=len(rows),
            created_by=_user(by),
        )
        ImportRow.objects.bulk_create(
            (
                ImportRow(run=run, number=n, values=dict(zip(headers, row, strict=True)))
                for n, row in enumerate(rows, 1)
            ),
            batch_size=1000,
        )
    logger.info("import %s uploaded: %s, %d rows", run.pk, importer, len(rows))
    return run


def _normal(text: str) -> str:
    return "".join(ch for ch in text.lower() if ch.isalnum())


def suggest_columns(run: ImportRun) -> dict[str, str]:
    """A first mapping for staff to check: columns whose name matches a field's key or label (ignoring case, spaces
    and punctuation)."""
    names: dict[str, str] = {}
    for f in registry.importer(run.importer).fields():
        names.setdefault(_normal(f.key), f.key)
        names.setdefault(_normal(str(f.label)), f.key)
        for alias in f.aliases:
            names.setdefault(_normal(str(alias)), f.key)
    suggested: dict[str, str] = {}
    for header in run.headers:
        key = names.get(_normal(header))
        if key is not None and key not in suggested.values():
            suggested[header] = key
    return suggested


def suggest_match_on(run: ImportRun, columns: dict[str, str]) -> str | None:
    """The first key rows can be matched on (in the importer's order: UUID, member number, email, ...) that one of
    ``columns`` fills, or ``None``."""
    mapped = set(columns.values())
    return next((key for key in registry.importer(run.importer).match_keys() if key in mapped), None)


def suggest_mapping(run: ImportRun, *, by: Subject) -> ImportRun:
    """Set the suggested mapping (``suggest_columns`` and ``suggest_match_on``) on a run, so a new import opens with
    the matching columns mapped (#199). A suggestion the subject may not use (a field they may not write) is left
    out: the run keeps no mapping and staff choose the fields."""
    columns = suggest_columns(run)
    if not columns:
        return run
    try:
        return set_mapping(run, columns=columns, match_on=suggest_match_on(run, columns), by=by)
    except ValidationError:
        return run


def check_mapping(run: ImportRun, columns: dict[str, str], match_on: str | None, by: Subject) -> list[str]:
    """Problems with a mapping for this run and this subject; empty when it can be used."""
    importer = registry.importer(run.importer)
    fields = {f.key: f for f in importer.fields()}
    problems = []
    for column, key in columns.items():
        if column not in run.headers:
            problems.append(_("The file has no column “%(column)s”.") % {"column": column})
        if key not in fields:
            problems.append(_("“%(key)s” is not a field this import can fill.") % {"key": key})
    mapped = list(columns.values())
    for key in sorted({k for k in mapped if mapped.count(k) > 1}):
        problems.append(_("Two columns are mapped to “%(key)s”.") % {"key": key})
    if match_on:
        if match_on not in importer.match_keys():
            problems.append(_("Rows cannot be matched on “%(key)s”.") % {"key": match_on})
        elif match_on not in mapped:
            problems.append(_("Map a column to “%(key)s” to match rows on it.") % {"key": match_on})
    if not problems:
        problems = importer.check_mapping(by, mapped)
    return problems


def set_mapping(run: ImportRun, *, columns: dict[str, str], match_on: str | None, by: Subject) -> ImportRun:
    """Use this mapping for the run. A new mapping needs a new test run before the import."""
    _require(by, IMPORT)
    columns = {c: k for c, k in columns.items() if k}
    if problems := check_mapping(run, columns, match_on, by):
        raise ValidationError(problems)
    with transaction.atomic():
        run = ImportRun.objects.select_for_update().get(pk=run.pk)
        if run.status not in (Status.UPLOADED, Status.TESTED):
            raise ValidationError(_("This import has started; its mapping cannot change."))
        run.columns, run.match_on = columns, match_on or ""
        run.status, run.test_counts, run.tested_at = Status.UPLOADED, {}, None
        run.save(update_fields=["columns", "match_on", "status", "test_counts", "tested_at"])
        run.rows.update(test_action="", test_messages=[])
    return run


def use_mapping(run: ImportRun, mapping: Mapping | ImportMapping | str, *, by: Subject) -> ImportRun:
    """Use a saved mapping (a row) or a ready-made one (a registered ``Mapping`` or its key)."""
    if isinstance(mapping, str):
        mapping = registry.mapping(mapping)
    if mapping.importer != run.importer:
        raise ValidationError(_("This mapping is for another kind of import."))
    columns = {c: k for c, k in mapping.columns.items() if c in run.headers}
    return set_mapping(run, columns=columns, match_on=mapping.match_on or None, by=by)


def save_mapping(run: ImportRun, name: str, *, by: Subject) -> ImportMapping:
    """Save the run's mapping under ``name`` (replacing a saved mapping of that name) to use again."""
    _require(by, SAVE_MAPPING)
    mapping, _created = ImportMapping.objects.update_or_create(
        importer=run.importer,
        name=name,
        defaults={"columns": run.columns, "match_on": run.match_on, "created_by": _user(by)},
    )
    return mapping


# --- test run and import ---


def start_test(run: ImportRun, *, by: Subject, queue: bool = True) -> ImportRun:
    """Queue the test run: every row is applied and the outcome recorded, then everything is rolled back.
    ``queue=False`` only checks and marks the run, for a caller that runs ``test_run`` itself."""
    from open_ams.imports.tasks import test_import

    return _start(
        run,
        by,
        test_import if queue else None,
        allowed=(Status.UPLOADED, Status.TESTED),
        status=Status.TESTING,
        test=True,
    )


def start_import(run: ImportRun, *, by: Subject, queue: bool = True) -> ImportRun:
    """Queue the import. It needs a finished test run of the current mapping; a failed import starts again where it
    stopped (rows already done are not done twice)."""
    from open_ams.imports.tasks import run_import as job

    return _start(
        run, by, job if queue else None, allowed=(Status.TESTED, Status.FAILED), status=Status.RUNNING, test=False
    )


def _start(run: ImportRun, by: Subject, job: Any, *, allowed: Iterable[str], status: str, test: bool) -> ImportRun:
    _require(by, IMPORT)
    with transaction.atomic():
        run = ImportRun.objects.select_for_update().get(pk=run.pk)
        if run.status not in allowed or (run.status == Status.FAILED and (test or run.started_at is None)):
            raise ValidationError(_("This import is not ready for that step."))
        if not run.columns:
            raise ValidationError(_("Map the columns first."))
        if problems := check_mapping(run, run.columns, run.match_on or None, by):
            raise ValidationError(problems)
        run.status, run.error = status, ""
        if test:
            run.tested_by = _user(by)
        else:
            run.started_by, run.started_at = _user(by), run.started_at or timezone.now()
        run.save(update_fields=["status", "error", "tested_by", "started_by", "started_at"])
        if job is not None:
            job.defer(run_id=run.pk)
    return run


class _Rollback(Exception):
    pass


def test_run(run_id: int) -> dict[str, int]:
    """The test run's job: apply every row inside one transaction, record the outcomes, roll the changes back."""
    run = ImportRun.objects.get(pk=run_id)
    results: list[ImportRow] = []
    try:
        with transaction.atomic():
            subject = _subject(run, run.tested_by)
            with history.context(source="import test", import_run=run.pk):
                for row in run.rows.order_by("number").iterator(chunk_size=CHUNK):
                    row.test_action, row.test_messages, _record, row.test_duplicates = _apply(run, row, subject)
                    results.append(row)
            raise _Rollback
    except _Rollback:
        pass
    except Exception as error:
        _fail(run, error)
        raise
    counts = _count(results, "test_")
    with transaction.atomic():
        ImportRow.objects.bulk_update(results, ["test_action", "test_messages", "test_duplicates"], batch_size=1000)
        run.status, run.test_counts, run.tested_at = Status.TESTED, counts, timezone.now()
        run.save(update_fields=["status", "test_counts", "tested_at"])
    logger.info("import %s tested: %s", run.pk, counts)
    return counts


def run_import(run_id: int) -> dict[str, int]:
    """The import's job: rows in chunks of ``CHUNK``, each row on its own savepoint, so one bad row is an error in
    the report and the rest go in. Rows already done (a restarted import) are skipped."""
    run = ImportRun.objects.get(pk=run_id)
    try:
        subject = _subject(run, run.started_by)
        with history.context(source="import", import_run=run.pk):
            while True:
                with transaction.atomic():
                    rows = list(run.rows.filter(action="").order_by("number")[:CHUNK])
                    if not rows:
                        break
                    for row in rows:
                        row.action, row.messages, record, row.duplicates = _apply(run, row, subject)
                        row.record_uuid = getattr(record, "uuid", None)
                    ImportRow.objects.bulk_update(rows, ["action", "messages", "record_uuid", "duplicates"])
    except Exception as error:
        _fail(run, error)
        raise
    counts = _count(run.rows.all(), "")
    run.status, run.counts, run.finished_at = Status.FINISHED, counts, timezone.now()
    run.save(update_fields=["status", "counts", "finished_at"])
    logger.info("import %s finished: %s", run.pk, counts)
    return counts


def _subject(run: ImportRun, user: Any) -> Subject:
    """The staff member the job acts for, checked again: their roles may have changed since they queued it."""
    if user is None or not user.is_active:
        raise PermissionDenied("the staff member who started the import has no active account")
    subject = staff(user)
    _require(subject, IMPORT)
    if problems := check_mapping(run, run.columns, run.match_on or None, subject):
        raise PermissionDenied("; ".join(problems))
    return subject


def _apply(run: ImportRun, row: ImportRow, subject: Subject) -> tuple[str, list[str], Any, int]:
    values = {}
    for column, key in run.columns.items():
        text = str(row.values.get(column, "")).strip()
        if text:
            values[key] = text
    token = registry._current_run.set(run)
    try:
        with transaction.atomic():
            outcome = registry.importer(run.importer).apply(values, match_on=run.match_on or None, subject=subject)
    except ValidationError as error:
        return Action.ERROR, _messages(error), None, 0
    except DatabaseError as error:
        # The database's own text can quote the row's values; the report gets the type only (D-0099).
        return (
            Action.ERROR,
            [_("The database refused this row (%(error)s).") % {"error": type(error).__name__}],
            None,
            0,
        )
    finally:
        registry._current_run.reset(token)
    return outcome.action, outcome.notes, outcome.record, outcome.duplicates


def _messages(error: ValidationError) -> list[str]:
    if hasattr(error, "error_dict"):
        return [
            f"{field}: {message}" if field != "__all__" else message
            for field, messages in error.message_dict.items()
            for message in messages
        ]
    return list(error.messages)


def _count(rows: Iterable[ImportRow], prefix: str) -> dict[str, int]:
    """Rows per outcome and the duplicates flagged, of the test run (``prefix="test_"``) or the import."""
    counts: Counter[str] = Counter(dict.fromkeys((*Action.ALL, "duplicates"), 0))
    for row in rows:
        counts[getattr(row, f"{prefix}action")] += 1
        counts["duplicates"] += getattr(row, f"{prefix}duplicates")
    return dict(counts)


def _fail(run: ImportRun, error: Exception) -> None:
    logger.error("import %s failed: %s", run.pk, type(error).__name__)
    ImportRun.objects.filter(pk=run.pk).update(status=Status.FAILED, error=type(error).__name__[:200])


# --- report ---


REPORT_COLUMNS = ("outcome", "messages", "record_uuid", "duplicates")


def report(run: ImportRun, out: IO[str], *, by: Subject) -> None:
    """Write the run's report as CSV: the file's columns, then the outcome of each row (the import's, or the test
    run's before the import), its messages, the record's UUID and the duplicates flagged. The download is recorded."""
    _require(by, VIEW)
    if run.rows_pruned_at is not None:
        raise ValidationError(_("The rows of this import have been deleted (retention); only its counts remain."))
    done = run.started_at is not None
    writer = csv.writer(out)
    writer.writerow([*run.headers, *(_label(c) for c in REPORT_COLUMNS)])
    for row in run.rows.order_by("number").iterator(chunk_size=1000):
        writer.writerow(
            _safe(cell)
            for cell in (
                *(row.values.get(h, "") for h in run.headers),
                (row.action if done else row.test_action),
                " | ".join(row.messages if done else row.test_messages),
                str(row.record_uuid or ""),
                str(row.duplicates if done else row.test_duplicates),
            )
        )
    history.record_access(_user(by), "download", obj=run, target="import report")


def _label(column: str) -> str:
    return {
        "outcome": _("Outcome"),
        "messages": _("Messages"),
        "record_uuid": _("Record UUID"),
        "duplicates": _("Possible duplicates"),
    }[column]


def _safe(cell: str) -> str:
    """Keep spreadsheets from running a cell as a formula (CSV injection)."""
    return "'" + cell if cell[:1] in ("=", "+", "-", "@", "\t", "\r") else cell
