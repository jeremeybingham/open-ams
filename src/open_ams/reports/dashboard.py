# SPDX-License-Identifier: AGPL-3.0-or-later
"""The staff dashboard (D-0074, D-0175): tiles on the admin home page, each linked to the report or screen behind it.

A tile is registered with ``register_tile(Tile(...))``. Most tiles show a standard report (D-0174) by its key:
``show="count"`` gives the number of rows it finds today (with ``compare=True``, also the number it found on the same
day last year: every relative date in the report moves back a year, so an operating year compares with the same part
of the one before, D-0177), ``show="table"`` gives a summary report's first
rows, each number linked to the rows behind it. A tile of its own gives a ``template`` and a ``context(request)``
function and says who sees it with ``shown(user)``. The core's tiles are below; a layer registers its own from its
``AppConfig.ready``.

Each staff user can hide, reorder and add tiles (``DashboardLayout``); an added tile is any report they can see. A tile
runs with its reader's permissions, like the report it shows: a report the reader may not run is left out of their
dashboard, and a tile whose query is slow says so and links to the report instead of holding up the page.
"""

import datetime
import logging
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from django.db import transaction
from django.urls import reverse
from django.utils.functional import Promise, lazy
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from open_ams import years
from open_ams.memberships.models import association_today
from open_ams.permissions import can, staff
from open_ams.reporting import CatalogueError, catalogue
from open_ams.reports import engine, service
from open_ams.reports.engine import ReportRefused
from open_ams.reports.models import DashboardLayout, Report

log = logging.getLogger(__name__)

TILE_TIMEOUT = 3  # seconds a tile's query may take before the tile gives up and links to its report
TILE_ROWS = 12  # the most rows a table tile shows
TASK_ROWS = 8  # the most tasks the My tasks tile lists
REPORT_PREFIX = "report:"


@dataclass(frozen=True)
class Tile:
    key: str
    label: str | Promise
    report: str = ""  # a standard report's key
    show: str = "count"  # "count" or "table"
    compare: bool = False  # a count tile: also the count on the same day last year
    template: str = ""  # a tile of its own: its template, its context and who sees it
    context: Callable[[Any], dict[str, Any]] | None = None
    shown: Callable[[Any], bool] | None = None
    order: int = 100
    note: str | Promise = ""  # a count tile: what exactly is counted, when the label alone could mislead

    def __post_init__(self) -> None:
        if ":" in self.key:
            raise ValueError(f"tile key {self.key!r} may not hold ':'")
        if bool(self.report) == bool(self.template):
            raise ValueError(f"tile {self.key!r} needs either a report or a template")
        if self.show not in {"count", "table"}:
            raise ValueError(f"tile {self.key!r}: unknown show {self.show!r}")


_tiles: dict[str, Tile] = {}


def register_tile(*items: Tile) -> None:
    for item in items:
        if item.key in _tiles:
            raise ValueError(f"tile {item.key!r} is registered twice")
        _tiles[item.key] = item


def tiles() -> list[Tile]:
    return sorted(_tiles.values(), key=lambda t: (t.order, t.key))


# --- whose tiles, in which order ---


@dataclass
class Entry:
    """One tile on one user's dashboard."""

    id: str  # the tile key, or "report:<pk>"
    label: str
    hidden: bool = False
    tile: Tile | None = None  # a registered tile
    report: Report | None = None  # the report it shows, if any

    @property
    def added(self) -> bool:
        return self.tile is None


def layout_of(user: Any) -> DashboardLayout:
    return DashboardLayout.objects.filter(user=user).first() or DashboardLayout(user=user)


def _standard(user: Any) -> dict[str, Report]:
    keys = [t.report for t in _tiles.values() if t.report]
    found = service.visible_reports(user).filter(standard_key__in=keys)
    return {r.standard_key: r for r in found}


def _may_run(user: Any, report: Report) -> bool:
    """Whether the user may see the report's rows at all (a tile they could never run is left out)."""
    try:
        source = catalogue.source(report.definition["source"])
    except CatalogueError, KeyError, TypeError:
        return True  # a report gone wrong after an upgrade: its tile says so
    return not source.permission or can(staff(user), source.permission)


def entries(user: Any, layout: DashboardLayout | None = None) -> list[Entry]:
    """Every tile the user may have, hidden ones included, in their order."""
    layout = layout or layout_of(user)
    standard = _standard(user)
    found: dict[str, Entry] = {}
    for tile in tiles():
        if tile.report:
            report = standard.get(tile.report)
            if report is None or not _may_run(user, report):
                continue
            found[tile.key] = Entry(tile.key, str(tile.label), tile=tile, report=report)
        elif tile.shown is None or tile.shown(user):
            found[tile.key] = Entry(tile.key, str(tile.label), tile=tile)
    added = [i for i in layout.order if isinstance(i, str) and i.startswith(REPORT_PREFIX)]
    pks = [int(i.removeprefix(REPORT_PREFIX)) for i in added if i.removeprefix(REPORT_PREFIX).isdigit()]
    for report in service.visible_reports(user).filter(pk__in=pks):
        if _may_run(user, report):
            found[f"{REPORT_PREFIX}{report.pk}"] = Entry(f"{REPORT_PREFIX}{report.pk}", report.name, report=report)
    ordered = [found[i] for i in dict.fromkeys(layout.order) if i in found]
    ordered += [e for i, e in found.items() if i not in layout.order]
    hidden = set(layout.hidden)
    for entry in ordered:
        entry.hidden = entry.id in hidden
    return ordered


def change(user: Any, action: str, item: str) -> bool:
    """Change the user's layout: ``up``, ``down``, ``hide``, ``show``, ``add`` (``item`` is a report's pk),
    ``remove`` (an added report) or ``reset``. Returns whether anything changed."""
    with transaction.atomic():
        layout = DashboardLayout.objects.select_for_update().filter(user=user).first() or DashboardLayout(user=user)
        if action == "reset":
            if layout.pk:
                layout.delete()
            return True
        ids = [e.id for e in entries(user, layout)]
        hidden = [i for i in layout.hidden if i in ids]
        if action == "add":
            if not item.isdigit() or not service.visible_reports(user).filter(pk=int(item)).exists():
                return False
            item = f"{REPORT_PREFIX}{item}"
            if item in ids:
                if item not in hidden:
                    return False
                hidden.remove(item)
            else:
                ids.append(item)
        elif item not in ids:
            return False
        elif action in {"up", "down"}:
            at = ids.index(item)
            to = at - 1 if action == "up" else at + 1
            if not 0 <= to < len(ids):
                return False
            ids[at], ids[to] = ids[to], ids[at]
        elif action == "hide" and item not in hidden:
            hidden.append(item)
        elif action == "show" and item in hidden:
            hidden.remove(item)
        elif action == "remove" and item.startswith(REPORT_PREFIX):
            ids.remove(item)
            hidden = [i for i in hidden if i != item]
        else:
            return False
        layout.order, layout.hidden = ids, hidden
        layout.save()
    return True


# --- what a tile shows ---


def same_day_last_year(day: datetime.date) -> datetime.date:
    try:
        return day.replace(year=day.year - 1)
    except ValueError:  # 29 February
        return day.replace(year=day.year - 1, day=28)


def _report_context(request: Any, report: Report, show: str, compare: bool, note: str = "") -> dict[str, Any]:
    url = reverse("open_ams_reports:report", args=[report.pk])
    context: dict[str, Any] = {"url": url, "report": report, "note": note}
    if report.problem:
        return {**context, "refused": report.problem}
    subject, today = staff(request.user), association_today()
    definition = report.definition
    try:
        if show == "table" and definition.get("shape") == "summary":
            # Only the outer grouping, with its totals ("Active 241"): the full table does not fit a tile.
            limit = min(definition.get("limit") or TILE_ROWS, TILE_ROWS)
            outer = {
                **definition, "limit": limit, "groups": definition["groups"][:1],
                "totals": {"subtotals": False, "grand_total": False},
            }  # fmt: skip
            prepared = engine.prepare(subject, outer, today=today)
            result = engine.run(prepared, timeout=TILE_TIMEOUT, max_rows=TILE_ROWS)
            rows = service.table(result)
            for row in rows:
                row["label"] = row["cells"][0]["text"] if row["cells"] else ""
            return {
                **context, "result": result, "headers": result.headers, "rows": rows,
                "label_header": result.headers[0].label if result.headers else "",
                "drill_url": reverse("open_ams_reports:drill", args=[report.pk]),
            }  # fmt: skip
        context["count"] = engine.count(engine.prepare(subject, definition, today=today), timeout=TILE_TIMEOUT)
        if compare:
            context["year"] = years.span(*years.operating_year(today))
            before = engine.prepare(subject, definition, today=same_day_last_year(today))
            context["last_year"] = engine.count(before, timeout=TILE_TIMEOUT)
            context["change"] = context["count"] - context["last_year"]
    except ReportRefused as error:
        context["refused"] = str(error)
    except engine.TooBig, engine.TimedOut:
        log.info("dashboard tile too slow", extra={"fields": {"report": report.pk}})
        context["refused"] = _("This takes too long to show here; open the report.")
    return context


def render(request: Any) -> list[dict[str, Any]]:
    """The user's visible tiles, ready for the template."""
    shown = []
    for entry in entries(request.user):
        if entry.hidden:
            continue
        tile = entry.tile
        if tile is not None and tile.template:
            item = {"template": tile.template, **(tile.context(request) if tile.context else {})}
        elif tile is not None:
            item = {"template": "reports/dashboard/report_tile.html"}
            item.update(_report_context(request, entry.report, tile.show, tile.compare, str(tile.note)))
        else:
            show = "table" if entry.report.shape == "summary" else "count"
            item = {"template": "reports/dashboard/report_tile.html"}
            item.update(_report_context(request, entry.report, show, False))
        shown.append({"id": entry.id, "label": entry.label, **item})
    return shown


# --- the core's tiles ---


def _queue_shown(user: Any) -> bool:
    from open_ams.attention.core import visible_sources

    return bool(visible_sources(staff(user)))


def _queue_context(request: Any) -> dict[str, Any]:
    from open_ams.attention.core import open_counts, source

    counts = open_counts(staff(request.user))
    return {
        "url": reverse("open_ams_attention:queue"),
        "counts": [(kind, source(kind).label, n) for kind, n in counts.items() if n],
    }


def _favourites_shown(user: Any) -> bool:
    return can(staff(user), service.VIEW)


def _favourites_context(request: Any) -> dict[str, Any]:
    ids = service.favourite_ids(request.user)
    return {
        "url": reverse("open_ams_reports:index"),
        "reports": list(service.visible_reports(request.user).filter(pk__in=ids)),
    }


def _tasks_shown(user: Any) -> bool:
    return can(staff(user), "staffwork.view_task")


def _tasks_context(request: Any) -> dict[str, Any]:
    from open_ams.staffwork.models import Task

    today = years.today()
    mine = Task.objects.filter(assignee=request.user, done_at__isnull=True).order_by("due_date", "pk")
    rows = list(mine[:TASK_ROWS])
    return {
        "url": reverse("open_ams_staffwork:tasks"),
        "tasks": [{"task": t, "overdue": t.due_date is not None and t.due_date < today} for t in rows],
        "more": mine.count() - len(rows),
        "may_change": can(staff(request.user), "staffwork.change_task"),
    }


def _in_this_year(label: Promise) -> Promise:
    """``label`` naming the operating year today falls in (``2026`` or ``2026-27``, D-0177), worked out when shown."""
    return lazy(lambda: str(label) % {"year": years.name(years.operating_year(years.today())[0])}, str)()


register_tile(
    Tile("needs-attention", gettext_lazy("Needs attention"), template="reports/dashboard/queue_tile.html",
         context=_queue_context, shown=_queue_shown, order=10),
    Tile("members-by-status-and-type", gettext_lazy("Members by status and type"),
         report="members-by-status-and-type", show="table", order=20),
    Tile("joins", _in_this_year(gettext_lazy("Joins in %(year)s")), report="joins", compare=True, order=30),
    Tile("drops", _in_this_year(gettext_lazy("Drops in %(year)s")), report="drops", compare=True, order=40),
    Tile("renewals", _in_this_year(gettext_lazy("Renewals in %(year)s")), report="renewals", compare=True, order=50,
         note=gettext_lazy("Renewal terms recorded, not memberships renewed.")),
    Tile("requirements-at-risk", gettext_lazy("Requirements at risk"), report="requirements-not-met", order=60),
    Tile("my-tasks", gettext_lazy("My tasks"), template="reports/dashboard/tasks_tile.html",
         context=_tasks_context, shown=_tasks_shown, order=65),
    Tile("favourite-reports", gettext_lazy("Your favourite reports"), template="reports/dashboard/favourites_tile.html",
         context=_favourites_context, shown=_favourites_shown, order=90),
)  # fmt: skip
