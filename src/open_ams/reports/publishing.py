# SPDX-License-Identifier: AGPL-3.0-or-later
"""Published reports (D-0081, D-0107, D-0108, D-0173): publishing a report or saved list, its stored runs, the hybrid
refresh, the publisher's permissions, secret URLs, outputs and pruning.

A publication runs with its **publisher's** permissions (never the caller's). Before each run the publisher is
checked: still active, still allowed to publish, still able to open the report or list and to see each of its fields
and columns. When that fails the publication **stops** (``stopped_at``, ``stop_reason``): fetches are refused and it
waits in "Needs attention" until someone takes it over.

**Refresh.** A fetch of ``latest`` gets the newest finished run for its parameters at once when it is younger than
the publication's maximum age. Otherwise the report is run again at once when it is small and quick enough (the
staff screen's limits, ``REPORT_INLINE_ROWS`` and ``REPORT_TIMEOUT``); if not, the old result is given (marked stale)
and a background run is started, or, with no result yet, the caller is told to come back (``202``). A transaction-
level advisory lock per publication and parameters makes concurrent fetches share one run: the second waits for the
first and gets its result. At most one background run per publication and parameters is waiting or running
(a partial unique constraint).

Runs are logged with IDs and counts only (D-0099).
"""

import datetime
import hashlib
import hmac
import json
import logging
from dataclasses import dataclass
from typing import Any

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.db import connection, transaction
from django.http import HttpResponse, QueryDict, StreamingHttpResponse
from django.utils import timezone
from django.utils.translation import gettext as _

from open_ams.lists import service as lists
from open_ams.memberships.models import association_today
from open_ams.permissions import Subject, can, staff
from open_ams.reporting import CatalogueError, catalogue, filters
from open_ams.reporting import output as layout
from open_ams.reports import definition as spec
from open_ams.reports import engine, output, service
from open_ams.reports.engine import ReportRefused, Result
from open_ams.reports.models import Publication, PublishedRun, RunMode, RunState, new_secret

log = logging.getLogger(__name__)

PUBLISH = "reports.publish_report"
FORMATS = {
    "json": layout.JSON_TYPE,
    "ndjson": layout.NDJSON_TYPE,
    "csv": "text/csv; charset=utf-8",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "pdf": "application/pdf",
}
ACTIVE = (RunState.QUEUED, RunState.RUNNING)


class Stopped(Exception):
    """The publication cannot run for its publisher (or was stopped before); the message says why."""


class BadParameters(Exception):
    """The query string does not fit the report's parameters; the message is for the caller."""


def may_publish(user: Any) -> bool:
    return can(staff(user), PUBLISH)


# --- the publisher's permissions ---


def _publisher(pub: Publication) -> Subject:
    user = pub.publisher
    if user is None or not user.is_active:
        raise Stopped(_("The person who published it has left or their login is turned off."))
    subject = staff(user)
    if not can(subject, PUBLISH):
        raise Stopped(_("The person who published it may no longer publish reports."))
    if pub.report_id is not None and not service.visible_reports(user).filter(pk=pub.report_id).exists():
        raise Stopped(_("The person who published it can no longer open the report."))
    if pub.saved_list_id is not None and not lists.visible_lists(user).filter(pk=pub.saved_list_id).exists():
        raise Stopped(_("The person who published it can no longer open the saved list."))
    return subject


def _prepare(pub: Publication, values: dict | None) -> tuple[Subject, engine.Prepared | None]:
    """Check that the publication runs for its publisher, as far as can be known without running it."""
    subject = _publisher(pub)
    if pub.report is not None:
        if pub.report.problem:
            raise Stopped(pub.report.problem)
        try:
            prepared = engine.prepare(subject, pub.report.definition, values, today=association_today())
        except ReportRefused as error:
            raise Stopped(str(error)) from None
        if prepared.hidden_columns:
            raise Stopped(_("The person who published it can no longer see every column."))
        return subject, prepared
    if output.hidden_list_columns(subject, pub.saved_list):
        raise Stopped(_("The person who published it can no longer see every column."))
    try:
        lists.rows(subject, pub.saved_list)
    except lists.ListRefused as error:
        raise Stopped(str(error)) from None
    return subject, None


def execute(pub: Publication, values: dict, *, timeout: float | None, max_rows: int) -> Result:
    """Run the publication for its publisher. Raises ``Stopped``, ``engine.TooBig`` and ``engine.TimedOut``."""
    if pub.stopped_at is not None:
        raise Stopped(pub.stop_reason)
    subject, prepared = _prepare(pub, values)
    if prepared is not None:
        return engine.run(prepared, timeout=timeout, max_rows=max_rows)
    try:
        return output.list_result(subject, pub.saved_list, timeout=timeout, max_rows=max_rows)
    except lists.ListRefused as error:
        raise Stopped(str(error)) from None


def stop(pub: Publication, reason: str) -> None:
    if pub.stopped_at is not None:
        return
    pub.stopped_at, pub.stop_reason = timezone.now(), reason[:300]
    pub.save(update_fields=["stopped_at", "stop_reason", "updated_at"])
    log.warning("published report stopped", extra={"fields": {"publication": pub.pk}})


# --- publishing, taking over, secret URLs ---


def publish(user: Any, *, key: str, report: Any = None, saved_list: Any = None, **fields: Any) -> Publication:
    """Publish a report or saved list under ``key`` with ``user`` as publisher; raises ``ValidationError`` when they
    may not or it does not run for them."""
    if not may_publish(user):
        raise ValidationError(_("You may not publish reports."))
    pub = Publication(key=key, report=report, saved_list=saved_list, publisher=user, **fields)
    try:
        _prepare(pub, None)
    except Stopped as error:
        raise ValidationError(str(error)) from None
    pub.full_clean()
    pub.save()
    log.info("report published", extra={"fields": {"publication": pub.pk}})
    return pub


def take_over(user: Any, pub: Publication) -> None:
    """Make ``user`` the publisher (and start a stopped publication again) when it runs for them."""
    before = pub.publisher
    pub.publisher = user
    try:
        _prepare(pub, None)
    except Stopped as error:
        pub.publisher = before
        raise ValidationError(str(error)) from None
    pub.stopped_at, pub.stop_reason = None, ""
    pub.save(update_fields=["publisher", "stopped_at", "stop_reason", "updated_at"])
    log.info("published report taken over", extra={"fields": {"publication": pub.pk}})


def personal_paths(pub: Publication) -> list[str]:
    """The fields the publication uses that hold personal data (or that this install no longer has)."""
    if pub.report is not None:
        source, used = pub.report.definition["source"], spec.paths(pub.report.definition)
        if pub.report.definition.get("saved_list"):
            from open_ams.lists.models import SavedList

            base = SavedList.objects.filter(pk=pub.report.definition["saved_list"]).first()
            if base is None:
                return ["saved_list"]
            used += _list_paths(base)
    else:
        source, used = pub.saved_list.source, _list_paths(pub.saved_list)
    found = []
    for path in used:
        try:
            personal = catalogue.resolve(source, path).personal
        except CatalogueError:
            personal = True
        if personal:
            found.append(path)
    return found


def _list_paths(saved_list: Any) -> list[str]:
    try:
        used = filters.paths(saved_list.definition)
    except filters.FilterError:
        used = ["filter"]
    return [*used, *saved_list.columns]


def may_have_secret(pub: Publication) -> bool:
    """Only a publication without personal data may have a secret URL (D-0081)."""
    return not personal_paths(pub)


def set_secret(pub: Publication) -> str:
    """Make (or replace) the secret URL's token."""
    if not may_have_secret(pub):
        raise ValidationError(_("Only a report whose fields hold no personal data may have a secret URL."))
    pub.secret = new_secret()
    pub.save(update_fields=["secret", "updated_at"])
    return pub.secret


def clear_secret(pub: Publication) -> None:
    pub.secret = ""
    pub.save(update_fields=["secret", "updated_at"])


def by_secret(key: str, secret: str) -> Publication | None:
    """The publication of a secret URL, when the URL is right and the publication still holds no personal data."""
    pub = Publication.objects.select_related("report", "saved_list", "publisher").filter(key=key).first()
    if pub is None or not pub.secret or not hmac.compare_digest(pub.secret, secret):
        return None
    return pub if may_have_secret(pub) else None


# --- parameters ---


def parameters_from(pub: Publication, query: QueryDict) -> dict:
    """The report's parameters from a query string (``?since=2026-01-01``; a parameter taking several values is
    repeated or comma-separated), checked and with defaults filled in. Unknown names are refused."""
    given = {k for k in query if k not in ("format",)}
    if pub.report is None:
        if given:
            raise BadParameters(_("A saved list takes no parameters."))
        return {}
    definition = pub.report.definition
    known = {p["key"]: p for p in definition.get("parameters", [])}
    unknown = sorted(given - set(known))
    if unknown:
        raise BadParameters(_("Unknown parameter: %(names)s.") % {"names": ", ".join(unknown)})
    found: dict[str, Any] = {}
    for key in given:
        items = [v.strip() for v in query.getlist(key) if v.strip()]
        if not items:
            continue
        if known[key].get("many"):
            found[key] = [p.strip() for v in items for p in v.split(",") if p.strip()]
        else:
            found[key] = items[0]
    try:
        return engine.check_parameters(definition, found)
    except ReportRefused as error:
        raise BadParameters(str(error)) from None


def parameters_key(values: dict) -> str:
    return hashlib.sha256(json.dumps(values, sort_keys=True, default=str).encode()).hexdigest()


# --- runs ---


@dataclass
class Fetched:
    """What a fetch of ``latest`` gives: a finished run to serve (``None`` when there is none yet), whether it is older
    than the maximum age, and the background run started or already running for it."""

    run: PublishedRun | None
    stale: bool = False
    pending: PublishedRun | None = None


def _latest(pub: Publication, key: str) -> PublishedRun | None:
    return (
        pub.runs.filter(parameters_key=key, state=RunState.DONE)
        .exclude(result="")
        .order_by("-finished_at", "-pk")
        .first()
    )


def _active(pub: Publication, key: str) -> PublishedRun | None:
    return pub.runs.filter(parameters_key=key, state__in=ACTIVE).first()


def fresh(pub: Publication, run: PublishedRun) -> bool:
    return run.finished_at is not None and run.finished_at >= timezone.now() - age_limit(pub)


def age_limit(pub: Publication) -> datetime.timedelta:
    return datetime.timedelta(minutes=pub.max_age_minutes)


def _lock(pub: Publication, key: str) -> None:
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", [f"published:{pub.pk}:{key}"])


def _queue(pub: Publication, values: dict, key: str) -> PublishedRun:
    run = PublishedRun.objects.create(
        publication=pub, parameters=values, parameters_key=key, mode=RunMode.BACKGROUND, state=RunState.QUEUED
    )
    from open_ams.reports.tasks import run_published

    transaction.on_commit(lambda: run_published.defer(run_id=run.pk))
    log.info("published report queued", extra={"fields": {"publication": pub.pk, "run": run.pk}})
    return run


def _finish(run: PublishedRun, result: Result) -> None:
    run.result.save("result.json.gz", ContentFile(result.dump()), save=False)
    run.state, run.rows, run.finished_at = RunState.DONE, result.count, timezone.now()
    run.save(update_fields=["result", "state", "rows", "finished_at"])
    log.info(
        "published report run",
        extra={"fields": {"publication": run.publication_id, "run": run.pk, "rows": result.count}},
    )
    from open_ams.reports import webhooks

    webhooks.queue(run)


def fetch(pub: Publication, values: dict) -> Fetched:
    """The result for ``GET latest`` (see the module docstring). Raises ``Stopped``."""
    if pub.stopped_at is not None:
        raise Stopped(pub.stop_reason)
    key = parameters_key(values)
    latest = _latest(pub, key)
    if latest is not None and fresh(pub, latest):
        return Fetched(latest)
    stopped = ""
    with transaction.atomic():
        _lock(pub, key)
        latest = _latest(pub, key)
        if latest is not None and fresh(pub, latest):
            return Fetched(latest)
        active = _active(pub, key)
        if active is not None:
            return Fetched(latest, latest is not None, active)
        started = timezone.now()
        try:
            result = execute(pub, values, timeout=settings.REPORT_TIMEOUT, max_rows=settings.REPORT_INLINE_ROWS)
        except engine.TooBig, engine.TimedOut:
            return Fetched(latest, latest is not None, _queue(pub, values, key))
        except Stopped as error:
            stopped = str(error)
        else:
            run = PublishedRun.objects.create(
                publication=pub, parameters=values, parameters_key=key, mode=RunMode.INLINE, state=RunState.RUNNING,
                started_at=started,
            )  # fmt: skip
            _finish(run, result)
            return Fetched(run)
    stop(pub, stopped)
    raise Stopped(stopped)


def latest_for_website(pub: Publication) -> PublishedRun | None:
    """The newest finished run with the default parameters, for a website page (D-0186): never runs the report
    while the page waits. When there is none, or it is older than the maximum age, a background run is started (or
    the one waiting is left to finish) and the old run, if any, is given. Raises ``Stopped`` and ``BadParameters``."""
    if pub.stopped_at is not None:
        raise Stopped(pub.stop_reason)
    values = parameters_from(pub, QueryDict(""))
    latest = _latest(pub, parameters_key(values))
    if latest is None or not fresh(pub, latest):
        request_run(pub, values)
    return latest


def request_run(pub: Publication, values: dict) -> PublishedRun:
    """``POST run``: a background run for these parameters (the one already waiting or running, if any)."""
    if pub.stopped_at is not None:
        raise Stopped(pub.stop_reason)
    key = parameters_key(values)
    with transaction.atomic():
        _lock(pub, key)
        return _active(pub, key) or _queue(pub, values, key)


def run_in_background(run_id: int) -> None:
    """The background job: run with the longer timeout and the most rows a report may make, and keep the result."""
    run = (
        PublishedRun.objects.select_related("publication__report", "publication__saved_list", "publication__publisher")
        .filter(pk=run_id, state=RunState.QUEUED)
        .first()
    )
    if run is None:
        return
    run.state = RunState.RUNNING
    run.save(update_fields=["state"])
    pub = run.publication
    try:
        result = execute(pub, run.parameters, timeout=settings.REPORT_JOB_TIMEOUT, max_rows=settings.REPORT_MAX_ROWS)
    except (Stopped, engine.TooBig, engine.TimedOut) as error:
        message = {
            engine.TooBig: _("The report makes more than %(count)s rows; narrow its filter or set a row limit.")
            % {"count": settings.REPORT_MAX_ROWS},
            engine.TimedOut: _("The report took too long and was stopped; narrow its filter."),
        }.get(type(error), str(error))
        run.state, run.error, run.finished_at = RunState.FAILED, message[:300], timezone.now()
        run.save(update_fields=["state", "error", "finished_at"])
        if isinstance(error, Stopped):
            stop(pub, str(error))
        log.warning("published report run failed", extra={"fields": {"run": run.pk, "error": type(error).__name__}})
        return
    with transaction.atomic():
        _finish(run, result)


def stored(run: PublishedRun) -> Result | None:
    if run.state != RunState.DONE or not run.result:
        return None
    try:
        with run.result.open("rb") as file:
            return Result.load(file.read())
    except FileNotFoundError, OSError, ValueError:
        return None


# --- outputs ---


def meta(pub: Publication, run: PublishedRun, result: Result) -> dict:
    as_of = pub.report.definition.get("as_of") if pub.report is not None else None
    if isinstance(as_of, dict) and "param" in as_of:
        as_of = run.parameters.get(as_of["param"])
    return output.meta(
        result,
        name=pub.name,
        source=pub.source,
        run=run.uuid,
        run_at=run.finished_at,
        parameters=run.parameters,
        as_of=as_of,
        publication=pub.key,
        report=pub.report_id,
        saved_list=pub.saved_list_id,
    )


def render(pub: Publication, run: PublishedRun, result: Result, fmt: str) -> HttpResponse:
    """A stored run in one format. The body never changes, so its ETag is the run and the format."""
    if fmt == "json":
        response = HttpResponse(layout.dumps(output.document(result, meta(pub, run, result))), FORMATS[fmt])
    elif fmt == "ndjson":
        response = StreamingHttpResponse(output.lines(result, meta(pub, run, result)), content_type=FORMATS[fmt])
    elif fmt == "csv":
        response = HttpResponse(service._csv(result), content_type=FORMATS[fmt])
    elif fmt == "xlsx":
        response = HttpResponse(service._xlsx(result, pub.name), content_type=FORMATS[fmt])
    elif fmt == "pdf":
        description = pub.report.description if pub.report is not None else ""
        response = HttpResponse(service._pdf(result, pub.name, description, run.finished_at), FORMATS[fmt])
    else:
        raise ValueError(fmt)
    if fmt in ("csv", "xlsx", "pdf"):
        response["Content-Disposition"] = f'attachment; filename="{pub.key}-{run.uuid.hex[:8]}.{fmt}"'
    return response


def etag(run: PublishedRun, fmt: str) -> str:
    return f'"{run.uuid.hex}-{fmt}"'


# --- retention (D-0108) ---


def prune(now: datetime.datetime | None = None) -> int:
    """Delete runs beyond each publication's last ``keep_runs`` finished runs and older than ``keep_days``: whichever
    keeps more. Runs waiting or running stay."""
    now = now or timezone.now()
    count = 0
    for pub in Publication.objects.all():
        kept = pub.runs.filter(state=RunState.DONE).order_by("-finished_at", "-pk").values_list("pk", flat=True)
        cutoff = now - datetime.timedelta(days=pub.keep_days)
        old = (
            pub.runs.exclude(pk__in=list(kept[: pub.keep_runs])).exclude(state__in=ACTIVE).filter(started_at__lt=cutoff)
        )
        for run in old:
            if run.result:
                run.result.delete(save=False)
            run.delete()
            count += 1
    return count
