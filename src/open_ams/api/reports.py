# SPDX-License-Identifier: AGPL-3.0-or-later
"""Published reports in the API (D-0081, D-0107, D-0173): ``/api/v1/reports/``.

A client reads only the published reports named on it (``ApiClient.published_reports``); the report runs with its
publisher's permissions, never the client's. Formats: ``json`` and ``ndjson`` (the layout in
``open_ams.reporting.output``), ``csv``, ``xlsx``, ``pdf``. Parameters come from the query string.

- ``GET reports/`` lists the client's published reports.
- ``GET reports/<key>/latest.<fmt>`` gives the newest result, running the report again when it is older than the
  publication's maximum age (see ``open_ams.reports.publishing``). ``202`` with ``Location`` when a background run has
  started and there is no result yet; a stale result carries ``X-Open-AMS-Stale: 1``.
- ``POST reports/<key>/run`` starts (or joins) a background run: ``202`` with ``Location`` of the run.
- ``GET reports/<key>/runs/<uuid>/`` is the run's state; ``GET reports/<key>/runs/<uuid>.<fmt>`` its result.
- ``GET reports/<key>/s/<secret>/latest.<fmt>`` is the secret URL: no token, only for reports without personal
  fields.

Results are unchanging, so each answer has ``ETag`` (run and format; ``If-None-Match`` gives ``304``),
``Last-Modified`` and ``Cache-Control: private`` with what is left of the maximum age.
"""

import datetime
from typing import Literal
from uuid import UUID

from django.http import HttpRequest, HttpResponse
from django.urls import reverse
from django.utils.http import http_date
from ninja import Router, Schema
from ninja.errors import HttpError

from open_ams.api.models import ApiClient
from open_ams.reports import publishing
from open_ams.reports.models import Publication, PublishedRun, RunState

router = Router(tags=["reports"])

Format = Literal["json", "ndjson", "csv", "xlsx", "pdf"]


class PublicationOut(Schema):
    key: str
    name: str
    source: str
    max_age_minutes: int
    parameters: list[dict]
    stopped: bool
    latest: str


class RunOut(Schema):
    run: UUID
    state: str
    rows: int | None
    parameters: dict
    started_at: datetime.datetime
    finished_at: datetime.datetime | None
    error: str
    links: dict[str, str]


def _publication(request: HttpRequest, key: str) -> Publication:
    client: ApiClient = request.auth
    pub = client.published_reports.select_related("report", "saved_list", "publisher").filter(key=key).first()
    if pub is None:
        raise HttpError(404, "Not found.")
    return pub


def _parameters(pub: Publication, request: HttpRequest) -> dict:
    try:
        return publishing.parameters_from(pub, request.GET)
    except publishing.BadParameters as error:
        raise HttpError(422, str(error)) from None


def _stopped(error: publishing.Stopped) -> HttpError:
    return HttpError(503, f"This published report is stopped: {error}")


def _run_url(run: PublishedRun) -> str:
    return reverse("api-v1:report_run", kwargs={"key": run.publication.key, "run": run.uuid})


def _accepted(run: PublishedRun) -> HttpResponse:
    response = HttpResponse(
        f'{{"run":"{run.uuid}","state":"{run.state}"}}', content_type="application/json", status=202
    )
    response["Location"] = _run_url(run)
    response["Retry-After"] = "10"
    return response


def _serve(request: HttpRequest, pub: Publication, run: PublishedRun, fmt: str, *, stale: bool = False) -> HttpResponse:
    tag = publishing.etag(run, fmt)
    age = 0
    if run.finished_at is not None:
        left = run.finished_at + publishing.age_limit(pub) - datetime.datetime.now(datetime.UTC)
        age = max(0, int(left.total_seconds()))
    if tag in [t.strip() for t in request.headers.get("If-None-Match", "").split(",")]:
        response = HttpResponse(status=304)
    else:
        result = publishing.stored(run)
        if result is None:
            raise HttpError(410, "This run's result is no longer kept.")
        response = publishing.render(pub, run, result, fmt)
    response["ETag"] = tag
    response["Cache-Control"] = f"private, max-age={age}"
    response["X-Open-AMS-Run"] = str(run.uuid)
    if run.finished_at is not None:
        response["Last-Modified"] = http_date(run.finished_at.timestamp())
    if stale:
        response["X-Open-AMS-Stale"] = "1"
    return response


def _latest(request: HttpRequest, pub: Publication, fmt: str) -> HttpResponse:
    values = _parameters(pub, request)
    try:
        fetched = publishing.fetch(pub, values)
    except publishing.Stopped as error:
        raise _stopped(error) from None
    if fetched.run is None:
        return _accepted(fetched.pending)
    return _serve(request, pub, fetched.run, fmt, stale=fetched.stale)


@router.get("/", response=list[PublicationOut], summary="Published reports this client may read")
def list_reports(request: HttpRequest) -> list[dict]:
    client: ApiClient = request.auth
    found = []
    for pub in client.published_reports.select_related("report", "saved_list").order_by("key"):
        params = pub.report.definition.get("parameters", []) if pub.report is not None else []
        found.append({
            "key": pub.key,
            "name": pub.name,
            "source": pub.source,
            "max_age_minutes": pub.max_age_minutes,
            "parameters": [
                {k: p.get(k) for k in ("key", "label", "many", "default")} for p in params
            ],
            "stopped": pub.stopped_at is not None,
            "latest": reverse("api-v1:report_latest", kwargs={"key": pub.key, "fmt": "json"}),
        })  # fmt: skip
    return found


@router.get("/{slug:key}/latest.{fmt}", url_name="report_latest", summary="The newest result")
def latest(request: HttpRequest, key: str, fmt: Format) -> HttpResponse:
    return _latest(request, _publication(request, key), fmt)


@router.post("/{slug:key}/run", url_name="report_request_run", summary="Start a run")
def request_run(request: HttpRequest, key: str) -> HttpResponse:
    pub = _publication(request, key)
    values = _parameters(pub, request)
    try:
        run = publishing.request_run(pub, values)
    except publishing.Stopped as error:
        raise _stopped(error) from None
    return _accepted(run)


def _run(request: HttpRequest, key: str, run: UUID) -> tuple[Publication, PublishedRun]:
    pub = _publication(request, key)
    found = pub.runs.filter(uuid=run).first()
    if found is None:
        raise HttpError(404, "Not found.")
    return pub, found


@router.get("/{slug:key}/runs/{uuid:run}/", url_name="report_run", response=RunOut, summary="A run's state")
def run_state(request: HttpRequest, key: str, run: UUID) -> dict:
    pub, found = _run(request, key, run)
    files = {
        fmt: reverse("api-v1:report_run_file", kwargs={"key": pub.key, "run": found.uuid, "fmt": fmt})
        for fmt in publishing.FORMATS
    }
    return {
        "run": found.uuid,
        "state": found.state,
        "rows": found.rows,
        "parameters": found.parameters,
        "started_at": found.started_at,
        "finished_at": found.finished_at,
        "error": found.error,
        "links": files if found.state == RunState.DONE else {},
    }


@router.get("/{slug:key}/runs/{uuid:run}.{fmt}", url_name="report_run_file", summary="A run's result")
def run_file(request: HttpRequest, key: str, run: UUID, fmt: Format) -> HttpResponse:
    pub, found = _run(request, key, run)
    if found.state != RunState.DONE:
        raise HttpError(409, "This run has not finished.")
    return _serve(request, pub, found, fmt)


@router.get(
    "/{slug:key}/s/{str:secret}/latest.{fmt}",
    auth=None,
    url_name="report_secret",
    summary="Secret URL",
    include_in_schema=False,
)
def secret_latest(request: HttpRequest, key: str, secret: str, fmt: Format) -> HttpResponse:
    pub = publishing.by_secret(key, secret)
    if pub is None:
        raise HttpError(404, "Not found.")
    return _latest(request, pub, fmt)
