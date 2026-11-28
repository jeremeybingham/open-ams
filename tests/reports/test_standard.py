# SPDX-License-Identifier: AGPL-3.0-or-later
"""Standard reports (#81, D-0074, D-0174): shipped definitions written on migrate, run by staff, never changed in
place, copied to change. Names are invented."""

import datetime

import pytest
from django.urls import reverse

from open_ams.groups.models import Group, GroupMembership, GroupType, Position
from open_ams.lists.models import Sharing
from open_ams.memberships.models import MembershipType, Status
from open_ams.people.models import Person
from open_ams.reports import service, standard
from open_ams.reports.models import Report
from open_ams.reports.standard import StandardReport, register_standard
from tests.helpers import with_mfa
from tests.memberships.test_memberships import here, join, make_user  # noqa: F401 (here is a fixture)

pytestmark = pytest.mark.django_db

D = datetime.date


@pytest.fixture
def clerk():
    return make_user("clerk", "executive")


@pytest.fixture
def folk(here):  # noqa: F811
    regular = MembershipType.objects.create(code="regular", label="Regular")
    ada = Person.objects.create(given_name="Ada", family_name="Quill")
    ben = Person.objects.create(given_name="Ben", family_name="Rook")
    join(regular, ada, D(2025, 1, 10))
    join(regular, ben, D(2025, 3, 5), status=Status.LAPSED, ended_on=D(2026, 6, 1))
    return ada, ben


def stored(key: str) -> Report:
    return Report.objects.get(standard_key=key)


def test_every_standard_report_is_written_on_migrate_and_fits_the_builder():
    keys = [s.key for s in standard.standard_reports()]
    assert len(keys) >= 10
    for key in keys:
        report = stored(key)
        assert report.problem == "", key
        assert (report.sharing, report.owner_id, report.folder.name) == (Sharing.STAFF, None, "Standard reports")
        assert standard.definition_of(standard.standard_report(key)) == (report.definition, "")


def test_every_standard_report_runs_for_staff(folk, clerk):
    for item in standard.standard_reports():
        report = stored(item.key)
        outcome = service.run(clerk, report.definition, report=report, background_ok=False)
        assert outcome.result is not None, item.key


def test_the_active_roster_and_members_by_status_and_type(folk, clerk):
    roster = service.run(clerk, stored("active-roster").definition).result
    assert roster.count == 1 and any("Quill" in str(v) for v in roster.rows[0].cells)
    summary = service.run(clerk, stored("members-by-status-and-type").definition).result
    assert summary.count == 2  # one row for active, one for lapsed


def test_sync_puts_a_changed_standard_report_back_and_is_quiet_when_nothing_changed():
    report = stored("active-roster")
    Report.objects.filter(pk=report.pk).update(name="Renamed", definition={"version": 1})
    assert standard.sync() == ["active-roster"]
    report.refresh_from_db()
    assert report.name == "Active roster" and report.definition["source"] == "memberships"
    assert standard.sync() == []


def test_a_standard_report_whose_registration_is_gone_stays(monkeypatch):
    monkeypatch.setattr(standard, "_standard", {})
    assert standard.sync() == []
    assert Report.objects.filter(standard_key="active-roster").exists()


def test_a_layer_adds_a_standard_report_once(monkeypatch):
    monkeypatch.setattr(standard, "_standard", dict(standard._standard))
    extra = StandardReport(
        "layer-groups", "Groups by type", "",
        {"version": 1, "source": "groups", "shape": "summary", "groups": [{"field": "type"}],
         "summaries": [{"fn": "count"}]},
    )  # fmt: skip
    register_standard(extra)
    with pytest.raises(ValueError):
        register_standard(extra)
    assert standard.sync() == ["layer-groups"]
    assert stored("layer-groups").problem == ""


def test_a_standard_report_that_does_not_fit_is_written_with_its_problem(monkeypatch):
    monkeypatch.setattr(standard, "_standard", {})
    register_standard(StandardReport("broken", "Broken", "", {"version": 1, "source": "nowhere"}))
    standard.sync()
    assert stored("broken").problem


def test_nobody_changes_or_deletes_a_standard_report_but_anyone_may_copy_it(client, clerk):
    report = stored("committee-rosters")
    boss = make_user("boss", "executive")
    boss.is_superuser = True
    assert not service.may_change(clerk, report) and not service.may_change(boss, report)
    client.force_login(with_mfa(clerk))
    client.post(reverse("open_ams_reports:edit", args=[report.pk]), {"name": "Mine", "save": "1"})
    client.post(reverse("open_ams_reports:delete", args=[report.pk]))
    report.refresh_from_db()
    assert report.name == "Committee rosters"
    page = client.get(reverse("open_ams_reports:report", args=[report.pk])).content.decode()
    assert "A standard report" in page and "Make a copy" in page
    client.post(reverse("open_ams_reports:copy", args=[report.pk]))
    copy = Report.objects.get(copied_from=report)
    assert (copy.owner, copy.folder, copy.standard_key, copy.definition) == (clerk, None, None, report.definition)
    assert service.may_change(clerk, copy)
    index = client.get(reverse("open_ams_reports:index")).content.decode()
    assert "Standard reports" in index


def test_committee_rosters_show_who_sits_on_a_group_on_the_day(here, clerk):  # noqa: F811
    board = Group.objects.create(name="Board of directors", type=GroupType.objects.get(code="board"))
    chair = Position.objects.get(code="chair")
    ada = Person.objects.create(given_name="Ada", family_name="Quill")
    ben = Person.objects.create(given_name="Ben", family_name="Rook")
    GroupMembership.objects.create(group=board, person=ada, position=chair, start_date=D(2025, 1, 1))
    GroupMembership.objects.create(
        group=board, person=ben, position=chair, start_date=D(2020, 1, 1), end_date=D(2021, 1, 1)
    )
    definition = stored("committee-rosters").definition
    today = service.run(clerk, definition).result
    assert today.count == 1
    back_then = service.run(clerk, definition, {"on": "2020-06-01"}).result
    assert back_then.count == 1 and back_then.rows[0].cells != today.rows[0].cells


def test_this_year_in_the_standard_reports_is_the_operating_year():
    """#99, D-0177: every standard report that counts from the start of the year counts from the operating year's."""
    defaults = [
        p["default"]
        for s in standard.standard_reports()
        for p in s.definition.get("parameters", [])
        if p.get("default", {}).get("relative", "").endswith("year")
    ]
    assert len(defaults) >= 4
    assert all(d == {"relative": "this_operating_year"} for d in defaults)
