# SPDX-License-Identifier: AGPL-3.0-or-later
"""Standard reports (D-0074, D-0174): report definitions shipped with the code.

Each is an ordinary report definition (``definition.py``), so the builder can show how it is made and staff can save a
changed copy. After every ``migrate`` ``sync`` writes each registered one as a ``Report`` with ``standard_key`` set,
shared with all staff, in the "Standard reports" folder, and brings its name, description and definition up to the
code's. Nobody changes or deletes a standard report; a copy is the staff member's own. A standard report whose
registration is gone (a layer turned off) stays, and the upgrade check marks it when it no longer fits. Reports
counting "this year" start from the operating year (``this_operating_year``, D-0177), which is the calendar year unless
``OPEN_AMS_OPERATING_YEAR_START`` is set.

The core modules' reports are below. A layer registers its own from its ``AppConfig.ready`` with
``register_standard(StandardReport(...))``.
"""

import logging
from dataclasses import dataclass, field
from typing import Any

from django.db import transaction
from django.utils.functional import Promise
from django.utils.translation import gettext_lazy as _

log = logging.getLogger(__name__)

FOLDER = _("Standard reports")


@dataclass(frozen=True)
class StandardReport:
    key: str
    name: str | Promise
    description: str | Promise
    definition: dict[str, Any] = field(hash=False)
    order: int = 100


_standard: dict[str, StandardReport] = {}


def register_standard(*items: StandardReport) -> None:
    for item in items:
        if item.key in _standard:
            raise ValueError(f"standard report {item.key!r} is registered twice")
        _standard[item.key] = item


def standard_reports() -> list[StandardReport]:
    return sorted(_standard.values(), key=lambda s: (s.order, s.key))


def standard_report(key: str) -> StandardReport:
    return _standard[key]


def _plain(value: Any) -> Any:
    """A definition with its lazy labels turned into text in the active language (JSON holds no lazy strings)."""
    if isinstance(value, dict):
        return {k: _plain(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_plain(v) for v in value]
    return str(value) if isinstance(value, Promise) else value


def definition_of(item: StandardReport) -> tuple[dict[str, Any], str]:
    """The standard report's definition in canonical form, and why it does not fit this install (or ``""``)."""
    from open_ams.reports import definition as spec

    plain = _plain(item.definition)
    try:
        return spec.normalize(plain), ""
    except spec.DefinitionError as error:
        return plain, str(error)[:500]


def sync() -> list[str]:
    """Write every registered standard report into the database; returns the keys added or changed."""
    from open_ams.lists.models import Folder, Sharing
    from open_ams.reports.models import Report

    changed = []
    with transaction.atomic():
        folder = None
        for item in standard_reports():
            name, description = str(item.name), str(item.description)
            definition, problem = definition_of(item)
            existing = Report.objects.filter(standard_key=item.key).first()
            if existing is None:
                folder = folder or Folder.objects.get_or_create(name=str(FOLDER))[0]
                Report.objects.create(
                    standard_key=item.key, name=name, description=description, folder=folder,
                    definition=definition, sharing=Sharing.STAFF, owner=None, problem=problem,
                )  # fmt: skip
                changed.append(item.key)
            elif (existing.name, existing.description, existing.definition) != (name, description, definition):
                existing.name, existing.description, existing.definition = name, description, definition
                existing.problem = problem
                existing.save(update_fields=["name", "description", "definition", "problem", "updated_at"])
                changed.append(item.key)
    if changed:
        log.info("standard reports written", extra={"fields": {"reports": changed}})
    return changed


# --- the core modules' standard reports (D-0074: Appendix C, made generic) ---

V = 1

_IN_FORCE = ["active", "provisional", "suspended"]
_ENDED = ["lapsed", "terminated", "resigned"]

register_standard(
    StandardReport(
        "active-roster", _("Active roster"), _("Every membership in force today, by type and name."),
        {
            "version": V, "source": "memberships", "shape": "list",
            "filter": {"all": [{"field": "status", "op": "in", "value": ["active", "provisional"]}]},
            "columns": [
                {"field": "person.member_number"}, {"field": "person.name"}, {"field": "type"}, {"field": "status"},
                {"field": "joined_on"}, {"field": "term_end"},
            ],
            "sort": [{"by": "column", "index": 2}, {"by": "column", "index": 1}],
        },
        order=10,
    ),
    StandardReport(
        "joins", _("Joins by date range"),
        _("Memberships that started between two dates (the operating year so far unless changed)."),
        {
            "version": V, "source": "memberships", "shape": "list",
            "filter": {"all": [
                {"field": "joined_on", "op": "on_or_after", "value": {"param": "from"}},
                {"field": "joined_on", "op": "on_or_before", "value": {"param": "to"}},
            ]},
            "columns": [
                {"field": "joined_on"}, {"field": "person.member_number"}, {"field": "person.name"},
                {"field": "type"}, {"field": "status"},
            ],
            "sort": [{"by": "column", "index": 0}],
            "parameters": [
                {"key": "from", "label": _("Joined from"), "default": {"relative": "this_operating_year"}},
                {"key": "to", "label": _("Joined to"), "default": {"relative": "today"}},
            ],
        },
        order=20,
    ),
    StandardReport(
        "drops", _("Drops and terminations"),
        _("Memberships that lapsed, were terminated or resigned between two dates, with the reason."),
        {
            "version": V, "source": "membership_status_changes", "shape": "list",
            "filter": {"all": [
                {"field": "to_status", "op": "in", "value": _ENDED},
                {"field": "state", "op": "eq", "value": "applied"},
                {"field": "effective_on", "op": "on_or_after", "value": {"param": "from"}},
                {"field": "effective_on", "op": "on_or_before", "value": {"param": "to"}},
            ]},
            "columns": [
                {"field": "effective_on"}, {"field": "membership.person.member_number"},
                {"field": "membership.person.name"}, {"field": "membership.type"}, {"field": "from_status"},
                {"field": "to_status"}, {"field": "reason"},
            ],
            "sort": [{"by": "column", "index": 0}],
            "parameters": [
                {"key": "from", "label": _("From"), "default": {"relative": "this_operating_year"}},
                {"key": "to", "label": _("To"), "default": {"relative": "today"}},
            ],
        },
        order=30,
    ),
    StandardReport(
        "members-by-status-and-type", _("Members by status and type"),
        _("How many memberships of each type are in each status."),
        {
            "version": V, "source": "memberships", "shape": "summary",
            "groups": [{"field": "status", "by": "value"}, {"field": "type", "by": "value"}],
            "summaries": [{"fn": "count", "label": _("Memberships")}],
            "columns": [
                {"field": "person.member_number"}, {"field": "person.name"}, {"field": "type"}, {"field": "status"},
            ],
            "totals": {"subtotals": True, "grand_total": True},
        },
        order=40,
    ),
    StandardReport(
        "renewal-status", _("Renewal status"),
        _("Memberships whose latest term ends in the coming days (90 unless changed), and where each stands."),
        {
            "version": V, "source": "memberships", "shape": "list",
            "filter": {"all": [
                {"field": "status", "op": "in", "value": _IN_FORCE},
                {"field": "term_end", "op": "on_or_before", "value": {"param": "until"}},
            ]},
            "columns": [
                {"field": "term_end"}, {"field": "person.member_number"}, {"field": "person.name"}, {"field": "type"},
                {"field": "status"},
            ],
            "sort": [{"by": "column", "index": 0}],
            "parameters": [
                {"key": "until", "label": _("Term ends by"), "default": {"relative": "next_days", "arg": 90}},
            ],
        },
        order=50,
    ),
    StandardReport(
        "renewals", _("Renewals by date range"),
        _("Terms granted as renewals and recorded between two dates (the operating year so far unless changed)."),
        {
            "version": V, "source": "membership_terms", "shape": "list",
            "filter": {"all": [
                {"field": "granted", "op": "eq", "value": "renewal"},
                {"field": "created_at", "op": "on_or_after", "value": {"param": "from"}},
                {"field": "created_at", "op": "on_or_before", "value": {"param": "to"}},
            ]},
            "columns": [
                {"field": "created_at"}, {"field": "membership.person.member_number"},
                {"field": "membership.person.name"}, {"field": "membership.type"}, {"field": "start_date"},
                {"field": "end_date"},
            ],
            "sort": [{"by": "column", "index": 0}],
            "parameters": [
                {"key": "from", "label": _("Recorded from"), "default": {"relative": "this_operating_year"}},
                {"key": "to", "label": _("Recorded to"), "default": {"relative": "today"}},
            ],
        },
        order=60,
    ),
    StandardReport(
        "requirement-status-by-rule", _("Requirement status by rule"),
        _("How many people have met, are due, overdue or exempt for each requirement in its current cycles."),
        {
            "version": V, "source": "requirement_statuses", "shape": "summary",
            "groups": [{"field": "rule", "by": "value"}, {"field": "state", "by": "value"}],
            "summaries": [{"fn": "count", "label": _("People")}],
            "columns": [
                {"field": "person.member_number"}, {"field": "person.name"}, {"field": "deadline"},
                {"field": "progress"},
            ],
            "totals": {"subtotals": True, "grand_total": False},
        },
        order=110,
    ),
    StandardReport(
        "requirements-not-met", _("Non-compliant list"),
        _("Everyone due or overdue on a requirement, the nearest deadline first."),
        {
            "version": V, "source": "requirement_statuses", "shape": "list",
            "filter": {"all": [{"field": "state", "op": "in", "value": ["due", "overdue"]}]},
            "columns": [
                {"field": "deadline"}, {"field": "rule"}, {"field": "state"}, {"field": "person.member_number"},
                {"field": "person.name"}, {"field": "progress"},
            ],
            "sort": [{"by": "column", "index": 0}, {"by": "column", "index": 4}],
        },
        order=120,
    ),
    StandardReport(
        "credentials-expiring", _("Credentials expiring"),
        _("Credentials that expire in the coming days (90 unless changed)."),
        {
            "version": V, "source": "credentials", "shape": "list",
            "filter": {"all": [
                {"field": "expires_on", "op": "on_or_after", "value": {"relative": "today"}},
                {"field": "expires_on", "op": "on_or_before", "value": {"param": "until"}},
            ]},
            "columns": [
                {"field": "expires_on"}, {"field": "type"}, {"field": "number"}, {"field": "person.member_number"},
                {"field": "person.name"}, {"field": "status"},
            ],
            "sort": [{"by": "column", "index": 0}],
            "parameters": [
                {"key": "until", "label": _("Expires by"), "default": {"relative": "next_days", "arg": 90}},
            ],
        },
        order=130,
    ),
    StandardReport(
        "letters-in-batch", _("Letters in batch"),
        _("The letters and certificates issued by staff batches between two dates, by batch."),
        {
            "version": V, "source": "documents", "shape": "list",
            "filter": {"all": [
                {"field": "batch.created_at", "op": "not_empty"},
                {"field": "issued_on", "op": "on_or_after", "value": {"param": "from"}},
                {"field": "issued_on", "op": "on_or_before", "value": {"param": "to"}},
            ]},
            "columns": [
                {"field": "batch.title"}, {"field": "issued_on"}, {"field": "title"},
                {"field": "person.member_number"}, {"field": "name"}, {"field": "check_code"}, {"field": "valid"},
            ],
            "sort": [{"by": "column", "index": 0}, {"by": "column", "index": 4}],
            "parameters": [
                {"key": "from", "label": _("Issued from"), "default": {"relative": "this_operating_year"}},
                {"key": "to", "label": _("Issued to"), "default": {"relative": "today"}},
            ],
        },
        order=140,
    ),
    StandardReport(
        "committee-rosters", _("Committee rosters"),
        _("Who sits on each group today, with their position and term."),
        {
            "version": V, "source": "group_memberships", "shape": "list",
            "columns": [
                {"field": "group.name"}, {"field": "group.type"}, {"field": "position"},
                {"field": "person.member_number"}, {"field": "person.name"}, {"field": "start_date"},
                {"field": "end_date"},
            ],
            "sort": [{"by": "column", "index": 0}, {"by": "column", "index": 2}, {"by": "column", "index": 4}],
            "as_of": {"param": "on"},
            "parameters": [{"key": "on", "label": _("On"), "default": {"relative": "today"}}],
        },
        order=210,
    ),
)  # fmt: skip
