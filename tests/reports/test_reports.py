# SPDX-License-Identifier: AGPL-3.0-or-later
"""The report builder (#78, D-0171): definitions and their checks, list and summary results with subtotals, totals,
parameters and as-of dates, drill-down, the reader's permissions, background runs and their notice, exports, copies,
favourites, the upgrade check and the staff screens. Names are invented."""

import csv
import datetime
import io
import json
import re

import pytest
from django.core.exceptions import ValidationError
from django.core.management import CommandError, call_command
from django.http import QueryDict
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
from openpyxl import load_workbook

from open_ams.attention import queue
from open_ams.core.models import SensitiveField
from open_ams.history.models import AccessRecord
from open_ams.lists.models import Folder, Kind, SavedList, Sharing
from open_ams.memberships.models import MembershipType, Status
from open_ams.notifications.models import Message
from open_ams.people.models import Person
from open_ams.permissions import staff
from open_ams.reporting import filters
from open_ams.reports import definition as spec
from open_ams.reports import editor, engine, service
from open_ams.reports.models import Favourite, Report, ReportRun, RunMode, RunState
from open_ams.reports.service import ReportRefused
from tests.helpers import with_mfa
from tests.memberships.test_memberships import here, join, make_user  # noqa: F401 (here is a fixture)

pytestmark = pytest.mark.django_db

D = datetime.date


@pytest.fixture(autouse=True)
def birth_dates_on():
    SensitiveField.objects.create(source="people", field="birth_date")  # sensitive: hidden until turned on (D-0101)


@pytest.fixture
def folk(here):  # noqa: F811
    regular = MembershipType.objects.create(code="regular", label="Regular")
    associate = MembershipType.objects.create(code="associate", label="Associate")
    ada = Person.objects.create(given_name="Ada", family_name="Quill", birth_date=D(1980, 6, 15))
    ben = Person.objects.create(given_name="Ben", family_name="Rook", birth_date=D(1990, 1, 2))
    cal = Person.objects.create(given_name="Cal", family_name="Stone")
    join(regular, ada, D(2025, 1, 10))
    join(regular, ben, D(2026, 3, 5), status=Status.LAPSED, ended_on=D(2026, 6, 1))
    join(associate, cal, D(2026, 9, 1))
    return [ada, ben, cal]


@pytest.fixture
def clerk():
    return make_user("clerk", "executive")  # may see birth dates


@pytest.fixture
def counter():
    return make_user("counter", "accounting")


def members_list(**extra) -> dict:
    return {
        "version": 1, "source": "memberships", "shape": "list",
        "columns": [{"field": "person.given_name"}, {"field": "type"}, {"field": "joined_on", "label": "Joined"}],
    } | extra  # fmt: skip


def by_type_and_status(**extra) -> dict:
    return {
        "version": 1, "source": "memberships", "shape": "summary",
        "groups": [{"field": "type"}, {"field": "status"}],
        "summaries": [{"fn": "count", "label": "Memberships"}],
        "totals": {"subtotals": True, "grand_total": True},
    } | extra  # fmt: skip


def make_report(owner, definition, **fields) -> Report:
    return Report.objects.create(name="Members by type", owner=owner, definition=spec.normalize(definition), **fields)


def result_of(user, definition, parameters=None):
    return service.run(user, spec.normalize(definition), parameters).result


def names(result) -> list:
    return [r.cells[0] for r in result.rows if r.kind == "row"]


# --- definitions ---


def test_a_definition_is_checked_and_given_in_canonical_form():
    found = spec.normalize(by_type_and_status())
    assert found["groups"] == [{"field": "type", "by": "value"}, {"field": "status", "by": "value"}]
    assert found["summaries"] == [{"fn": "count", "field": "", "label": "Memberships"}]
    assert (found["sort"], found["limit"], found["as_of"], found["saved_list"]) == ([], None, None, None)
    assert spec.normalize(found) == found


@pytest.mark.parametrize(
    "definition",
    [
        {"version": 99, "source": "memberships", "shape": "list"},
        members_list(source="nowhere"),
        members_list(shape="pie"),
        members_list(columns=[]),
        members_list(columns=[{"field": "no_such_field"}]),
        by_type_and_status(groups=[]),
        by_type_and_status(summaries=[]),
        by_type_and_status(summaries=[{"fn": "sum", "field": "status"}]),
        by_type_and_status(groups=[{"field": "status", "by": "month"}]),
        members_list(sort=[{"by": "column", "index": 9}]),
        members_list(limit=0),
        members_list(parameters=[{"key": "since", "label": "Since", "default": "2026-01-01"}]),  # never used
        {"version": 1, "source": "people", "shape": "list", "columns": [{"field": "name"}], "as_of": "2026-01-01"},
    ],
)
def test_a_definition_that_does_not_fit_is_refused(definition):
    with pytest.raises(spec.DefinitionError):
        spec.normalize(definition)


def test_the_editor_turns_posted_fields_into_a_definition_and_back():
    post = QueryDict(mutable=True)
    post.update({"shape": "summary", "match": "all", "groups": "0", "conds": "1", "cols": "1", "col-0": "person.name"})
    post.update({"cond-0-group": "0", "cond-0-field": "joined_on", "cond-0-op": "after", "cond-0-param": "since"})
    post.update(
        {"grps": "2", "grp-0-field": "type", "grp-0-by": "value", "grp-1-field": "joined_on", "grp-1-by": "year"}
    )
    post.update({"sums": "1", "sum-0-fn": "count", "sum-0-label": "Members", "subtotals": "1", "grand_total": "1"})
    post.update({"sorts": "1", "sort-0-key": "summary:0", "sort-0-desc": "1", "limit": "50"})
    post.update(
        {"params": "1", "param-0-key": "since", "param-0-label": "Joined since", "param-0-default": "2026-01-01"}
    )
    state = editor.from_post(post, "memberships")
    found = spec.normalize(editor.definition(state, "memberships"))
    assert found["filter"] == {"all": [{"field": "joined_on", "op": "after", "value": {"param": "since"}}]}
    assert found["groups"][1] == {"field": "joined_on", "by": "year"}
    assert found["sort"] == [{"by": "summary", "index": 0, "desc": True}] and found["limit"] == 50
    assert found["parameters"][0] | {"default": None} == {
        "key": "since", "label": "Joined since", "default": None, "field": "joined_on", "many": False,
    }  # fmt: skip
    assert spec.normalize(editor.definition(editor.from_definition(found), "memberships")) == found
    editor.apply_button(state, "add:grouping:status", "memberships")
    assert state.groups[-1].field == "status"


# --- results ---


def test_a_list_report_sorts_limits_and_counts_every_row_found(folk, clerk):
    result = result_of(clerk, members_list(sort=[{"by": "column", "index": 2, "desc": True}], limit=2))
    assert names(result) == ["Cal", "Ben"]
    assert (result.count, result.truncated) == (3, True)
    assert result.rows[-1].kind == "total" and "3" in result.rows[-1].cells[0]
    assert [h.label for h in result.headers][2] == "Joined"


def test_a_summary_report_has_subtotals_and_a_grand_total(folk, clerk):
    result = result_of(clerk, by_type_and_status())
    assert [r.kind for r in result.rows] == ["row", "subtotal", "row", "row", "subtotal", "total"]
    assert [r.cells for r in result.rows] == [
        ["Associate", "active", 1], ["Associate", None, 1],
        ["Regular", "active", 1], ["Regular", "lapsed", 1], ["Regular", None, 2],
        [None, None, 3],
    ]  # fmt: skip
    assert [r.drill for r in result.rows][:2] == [["Associate", "active"], ["Associate"]]
    table = service.table(result)
    assert table[1]["label"] == "Subtotal" and table[-1]["label"] == "Total"
    # No label column of its own (#159): a subtotal names itself in the group it closes, the total in the first.
    assert all(len(row["cells"]) == len(result.headers) for row in table)
    assert [c["text"] for c in table[1]["cells"][:2]] == ["Associate", "Subtotal"]
    assert table[-1]["cells"][0]["text"] == "Total"


def test_a_summary_groups_dates_by_year_and_sorts_by_a_summary(folk, clerk):
    definition = by_type_and_status(
        groups=[{"field": "joined_on", "by": "year"}], sort=[{"by": "summary", "index": 0, "desc": True}]
    )
    result = result_of(clerk, definition)
    assert [r.cells for r in result.rows] == [["2026-01-01", 2], ["2025-01-01", 1], [None, 3]]


def test_a_parameter_takes_its_default_or_the_value_given(folk, clerk):
    definition = members_list(
        filter={"all": [{"field": "joined_on", "op": "after", "value": {"param": "since"}}]},
        parameters=[{"key": "since", "label": "Joined since", "default": "2026-01-01"}],
        sort=[{"by": "column", "index": 0}],
    )
    assert names(result_of(clerk, definition)) == ["Ben", "Cal"]
    assert names(result_of(clerk, definition, {"since": "2026-08-01"})) == ["Cal"]
    with pytest.raises(ReportRefused):
        result_of(clerk, definition, {"since": "not a date"})


def test_as_of_a_date_counts_the_rows_in_force_that_day(folk, clerk):
    on = members_list(sort=[{"by": "column", "index": 0}], as_of="2026-04-01")
    assert names(result_of(clerk, on)) == ["Ada", "Ben"]
    assert names(result_of(clerk, on | {"as_of": "2026-06-01"})) == ["Ada", "Ben"]  # the end day is in force
    assert names(result_of(clerk, on | {"as_of": "2026-06-02"})) == ["Ada"]
    asked = on | {"as_of": {"param": "day"}, "parameters": [{"key": "day", "label": "Day", "default": "2024-01-01"}]}
    assert names(result_of(clerk, asked)) == []
    assert names(result_of(clerk, asked, {"day": "2026-10-01"})) == ["Ada", "Cal"]


def test_a_report_can_start_from_a_saved_list(folk, clerk):
    started = SavedList.objects.create(
        name="Regulars", source="memberships", owner=clerk, columns=["type"],
        definition={"version": 1, "filter": {"all": [{"field": "type_code", "op": "eq", "value": "regular"}]}},
    )  # fmt: skip
    result = result_of(clerk, members_list(saved_list=started.pk, sort=[{"by": "column", "index": 0}]))
    assert names(result) == ["Ada", "Ben"]
    with pytest.raises(ValidationError):  # not shared with the counter
        service.check(staff(make_user("other", "executive")), members_list(saved_list=started.pk))


def test_drill_down_gives_the_rows_behind_a_number(folk, clerk):
    prepared = engine.prepare(staff(clerk), spec.normalize(by_type_and_status()), {}, today=D(2026, 11, 28))
    assert engine.drill_rows(prepared, ["Regular"]).count() == 2
    assert engine.drill_rows(prepared, ["Regular", "lapsed"]).get().person == folk[1]
    assert engine.drill_rows(prepared, []).count() == 3
    with pytest.raises(ReportRefused):
        engine.drill_rows(prepared, ["Regular", "lapsed", "more"])
    assert [c.path for c in engine.drill_columns(prepared)] == ["type", "status"]


# --- the reader's permissions ---


def test_a_shared_report_runs_with_the_readers_permissions(folk, clerk, counter):
    definition = {
        "version": 1,
        "source": "people",
        "shape": "list",
        "columns": [{"field": "name"}, {"field": "birth_date"}],
    }
    report = make_report(clerk, definition, sharing=Sharing.STAFF)
    assert len(service.run(clerk, report.definition).result.headers) == 2
    outcome = service.run(counter, report.definition)
    assert len(outcome.result.headers) == 1 and outcome.prepared.hidden_columns == 1
    with pytest.raises(ValidationError):  # nobody saves a report with a field they cannot see
        service.check(staff(counter), definition)
    filtered = definition | {"filter": {"all": [{"field": "birth_date", "op": "empty"}]}}
    with pytest.raises(ReportRefused):
        service.run(counter, spec.normalize(filtered))


def test_reports_are_private_shared_with_roles_or_with_all_staff(clerk, counter):
    mine = make_report(clerk, members_list())
    for_staff = make_report(clerk, members_list(), sharing=Sharing.STAFF)
    own = service.visible_reports  # the standard reports (D-0174) are shared with all staff too
    assert set(own(clerk).filter(standard_key=None)) == {mine, for_staff}
    assert set(own(counter).filter(standard_key=None)) == {for_staff}
    assert list(service.visible_reports(make_user("nobody"))) == []
    assert service.may_change(clerk, for_staff) and not service.may_change(counter, for_staff)


# --- runs ---


def test_every_run_is_logged_but_not_the_preview(folk, clerk):
    report = make_report(clerk, members_list())
    service.run(clerk, report.definition, report=report)
    service.run(clerk, report.definition, report=report, log_run=False)
    run = ReportRun.objects.get()
    assert (run.report, run.by, run.mode, run.state, run.rows) == (report, clerk, RunMode.INLINE, RunState.DONE, 3)


def test_a_big_report_runs_in_the_background_and_says_when_it_is_ready(folk, clerk, tmp_path):
    report = make_report(clerk, members_list())
    with override_settings(REPORT_INLINE_ROWS=1, MEDIA_ROOT=tmp_path):
        with pytest.raises(ReportRefused):
            service.run(clerk, report.definition, report=report, background_ok=False)
        outcome = service.run(clerk, report.definition, report=report)
        assert outcome.result is None and outcome.run.state == RunState.QUEUED
        service.run_in_background(outcome.run.pk)
        run = ReportRun.objects.get(pk=outcome.run.pk)
        assert (run.state, run.mode, run.rows) == (RunState.DONE, RunMode.BACKGROUND, 3)
        assert len(names(service.stored_result(run))) == 3
        assert Message.objects.filter(kind="reports.ready").count() == 1
        assert service.prune_results(timezone.now() + datetime.timedelta(days=30)) == 1
        run.refresh_from_db()
        assert service.stored_result(run) is None and not run.result


def test_a_background_run_too_big_even_there_fails_with_a_reason(folk, clerk, tmp_path):
    report = make_report(clerk, members_list())
    with override_settings(REPORT_INLINE_ROWS=1, REPORT_MAX_ROWS=2, MEDIA_ROOT=tmp_path):
        outcome = service.run(clerk, report.definition, report=report)
        service.run_in_background(outcome.run.pk)
    run = ReportRun.objects.get(pk=outcome.run.pk)
    assert run.state == RunState.FAILED and "2" in run.error


# --- exports ---


def test_exports_are_logged_and_csv_never_holds_a_formula(client, folk, clerk):
    folk[2].given_name = "=SUM(A1)"
    folk[2].save()
    report = make_report(clerk, members_list())
    client.force_login(with_mfa(clerk))
    text = client.get(reverse("open_ams_reports:export", args=[report.pk, "csv"])).content.decode()
    rows = list(csv.reader(io.StringIO(text.lstrip("﻿"))))
    assert rows[0] == ["given name", "membership type", "Joined"] or len(rows[0]) == 3
    assert "'=SUM(A1)" in [r[0] for r in rows]
    sheet = load_workbook(io.BytesIO(client.get(reverse("open_ams_reports:export", args=[report.pk, "xlsx"])).content))
    assert len(list(sheet.active.values)) >= 4
    pdf = client.get(reverse("open_ams_reports:export", args=[report.pk, "pdf"]))
    assert pdf.content.startswith(b"%PDF")
    records = AccessRecord.objects.filter(user=clerk).order_by("pk")
    assert [r.action for r in records] == ["export_csv", "export_xlsx", "export_pdf"]
    assert all(r.target.startswith("report-run:") for r in records)


def test_read_only_staff_may_not_export(client, folk):
    reader = make_user("reader", "read_only")
    report = make_report(reader, members_list())
    client.force_login(with_mfa(reader))
    client.get(reverse("open_ams_reports:export", args=[report.pk, "csv"]))
    assert not AccessRecord.objects.filter(action="export_csv").exists()
    page = client.get(reverse("open_ams_reports:report", args=[report.pk])).content
    assert reverse("open_ams_reports:export", args=[report.pk, "csv"]).encode() not in page


# --- copies, favourites and the upgrade check ---


def test_copies_and_favourites(clerk, counter):
    report = make_report(clerk, members_list(), sharing=Sharing.STAFF)
    made = service.copy(counter, report)
    assert (made.owner, made.sharing, made.copied_from, made.definition) == (
        counter, Sharing.PRIVATE, report, report.definition,
    )  # fmt: skip
    assert service.toggle_favourite(counter, report) is True
    assert service.favourite_ids(counter) == {report.pk}
    assert service.toggle_favourite(counter, report) is False and not Favourite.objects.exists()


def test_the_upgrade_check_marks_reports_that_no_longer_fit(clerk):
    good = make_report(clerk, members_list())
    bad = make_report(clerk, members_list())
    Report.objects.filter(pk=bad.pk).update(definition=members_list(columns=[{"field": "gone_field"}]))
    with pytest.raises(CommandError):
        call_command("check_reports", stdout=io.StringIO())
    bad.refresh_from_db()
    good.refresh_from_db()
    assert bad.problem and not good.problem
    items, _more = queue(staff(clerk), ["invalid_reports"])
    assert [i.item.key for i in items] == [str(bad.pk)]
    Report.objects.filter(pk=bad.pk).update(definition=members_list())
    out = io.StringIO()
    call_command("check_reports", stdout=out)
    assert "All reports fit" in out.getvalue()


# --- screens ---


def test_make_a_summary_report_on_the_editor_screen(client, folk, clerk):
    client.force_login(with_mfa(clerk))
    page = client.get(reverse("open_ams_reports:new") + "?source=memberships")
    assert page.status_code == 200 and b"oams-field-tree" in page.content
    base = {
        "name": "By type", "sharing": "private", "source": "memberships", "previous_source": "memberships",
        "shape": "summary", "match": "all", "groups": "0", "conds": "0", "cols": "0",
        "grps": "1", "grp-0-field": "type", "grp-0-by": "value", "sums": "1", "sum-0-fn": "count", "grand_total": "1",
    }  # fmt: skip
    preview = client.post(reverse("open_ams_reports:preview"), base)
    assert preview.status_code == 200 and b"Regular" in preview.content
    added = client.post(reverse("open_ams_reports:new"), base | {"do": "add:grouping:status"})
    assert b'name="grp-1-field"' in added.content
    saved = client.post(reverse("open_ams_reports:new"), base | {"do": "save", "new_folder": "Renewals"})
    report = Report.objects.get(standard_key=None)
    assert saved["Location"] == reverse("open_ams_reports:report", args=[report.pk])
    assert (report.owner, report.folder.name, report.shape) == (clerk, "Renewals", "summary")
    shown = client.get(saved["Location"])
    assert shown.status_code == 200 and b"Regular" in shown.content and b"d=%5B%22Regular%22%5D" in shown.content
    assert ReportRun.objects.count() == 1
    index = client.get(reverse("open_ams_reports:index"))
    assert b"By type" in index.content and b"Renewals" in index.content
    assert client.get(reverse("open_ams_reports:edit", args=[report.pk])).status_code == 200


def test_the_report_screen_has_one_action_bar_with_export_and_more_menus(folk, clerk):
    from django.test import Client

    report = make_report(clerk, by_type_and_status())
    client = Client(enforce_csrf_checks=True)
    client.force_login(with_mfa(clerk))
    page = client.get(reverse("open_ams_reports:report", args=[report.pk])).content.decode()
    bar = page.split('class="oams-actions"', 1)[1].split("<table", 1)[0]
    for kind in ("csv", "xlsx", "pdf", "json", "ndjson"):
        assert reverse("open_ams_reports:export", args=[report.pk, kind]) in bar
    assert "Export" in bar and "More" in bar
    assert 'form="oams-delete"' in bar and 'id="oams-delete"' in page
    assert ">Row</th>" not in page.replace(" ", "")  # no empty label column (#159)
    # The buttons in the menus submit hidden forms by form=: those carry the CSRF token.
    token = re.search(r'id="oams-favourite"[^>]*>.*?name="csrfmiddlewaretoken" value="([^"]+)"', page, re.S)[1]
    client.post(reverse("open_ams_reports:favourite", args=[report.pk]), {"csrfmiddlewaretoken": token})
    assert service.favourite_ids(clerk) == {report.pk}


def test_the_editor_numbers_only_the_steps_it_shows(client, folk, clerk):
    client.force_login(with_mfa(clerk))
    page = client.get(reverse("open_ams_reports:new") + "?source=memberships").content.decode()
    headings = re.findall(r'<h2 class="w-h3 oams-step">([^<]+)</h2>', page)
    assert headings and not any(re.match(r"\s*\d", h) for h in headings)  # numbered by a CSS counter (#159)


def test_drill_down_screen_and_keeping_the_rows_as_a_static_list(client, folk, clerk):
    report = make_report(clerk, by_type_and_status(columns=[{"field": "person.given_name"}, {"field": "status"}]))
    client.force_login(with_mfa(clerk))
    url = reverse("open_ams_reports:drill", args=[report.pk])
    page = client.get(url, {"d": json.dumps(["Regular"])})
    assert page.status_code == 200 and b"Ada" in page.content and b"Cal" not in page.content
    client.post(url, {"d": json.dumps(["Regular"]), "name": "Regulars"})
    kept = SavedList.objects.get()
    assert (kept.name, kept.kind, kept.owner, kept.rows.count()) == ("Regulars", Kind.STATIC, clerk, 2)
    assert client.get(url, {"d": "not json"}).status_code == 404


def test_a_report_with_parameters_asks_for_them(client, folk, clerk):
    definition = members_list(
        filter={"all": [{"field": "joined_on", "op": "after", "value": {"param": "since"}}]},
        parameters=[{"key": "since", "label": "Joined since", "default": "2026-01-01"}],
    )
    report = make_report(clerk, definition)
    client.force_login(with_mfa(clerk))
    url = reverse("open_ams_reports:report", args=[report.pk])
    page = client.get(url)
    assert b'name="param-since"' in page.content and b"Ben" in page.content
    later = client.get(url, {"param-since": "2026-08-01"})
    assert b"Ben" not in later.content and b"Cal" in later.content and b"param-since=2026-08-01" in later.content


def test_a_big_report_on_screen_goes_to_its_run_page(client, folk, clerk, tmp_path):
    report = make_report(clerk, members_list())
    client.force_login(with_mfa(clerk))
    with override_settings(REPORT_INLINE_ROWS=1, MEDIA_ROOT=tmp_path):
        response = client.get(reverse("open_ams_reports:report", args=[report.pk]))
        run = ReportRun.objects.get()
        assert response["Location"] == reverse("open_ams_reports:run", args=[run.pk])
        assert b"running in the background" in client.get(response["Location"]).content
        service.run_in_background(run.pk)
        done = client.get(response["Location"])
        assert b"Ada" in done.content
        assert client.get(reverse("open_ams_reports:run_export", args=[run.pk, "csv"])).status_code == 200
    other = make_user("other", "executive")
    client.force_login(with_mfa(other))
    assert client.get(reverse("open_ams_reports:run", args=[run.pk])).status_code in (302, 404)


def test_only_the_owner_changes_or_deletes_a_shared_report(client, clerk):
    shared = make_report(clerk, members_list(), sharing=Sharing.STAFF)
    other = make_user("other", "membership")
    client.force_login(with_mfa(other))
    assert client.get(reverse("open_ams_reports:report", args=[shared.pk])).status_code == 200
    client.post(reverse("open_ams_reports:delete", args=[shared.pk]))
    assert Report.objects.filter(pk=shared.pk).exists()
    client.post(reverse("open_ams_reports:copy", args=[shared.pk]))
    assert Report.objects.filter(owner=other, copied_from=shared).exists()
    client.post(reverse("open_ams_reports:favourite", args=[shared.pk]))
    assert service.favourite_ids(other) == {shared.pk}
    client.force_login(with_mfa(clerk))
    client.post(reverse("open_ams_reports:delete", args=[shared.pk]))
    assert not Report.objects.filter(pk=shared.pk).exists()


def test_filters_substitute_parameters():
    definition = {"version": 1, "filter": {"all": [{"field": "status", "op": "eq", "value": {"param": "s"}}]}}
    found = filters.normalize(definition, "memberships", params={"s": "active"})
    assert filters.parameter_uses(found)[0][0] == "s"
    assert filters.substitute(found, {"s": "lapsed"})["filter"]["all"][0]["value"] == "lapsed"
    with pytest.raises(filters.FilterError):
        filters.normalize(definition, "memberships")  # a parameter nobody declared
    assert Folder  # the reports reuse the lists' folders
