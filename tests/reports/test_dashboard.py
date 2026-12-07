# SPDX-License-Identifier: AGPL-3.0-or-later
"""The staff dashboard (#81, D-0074, D-0175): tiles from standard reports and the core's own tiles on the admin home
page, read with the reader's permissions; each user hides, reorders and adds tiles. Names are invented."""

import datetime
from types import SimpleNamespace

import pytest
from django.contrib.auth.models import Permission
from django.test import override_settings
from django.urls import reverse

from open_ams import years
from open_ams.lists.models import Sharing
from open_ams.memberships.models import MembershipTerm, MembershipType, Status, association_today
from open_ams.people.models import Person
from open_ams.reports import dashboard, engine, standard
from open_ams.reports.dashboard import Tile, same_day_last_year
from open_ams.reports.models import DashboardLayout, Report
from tests.helpers import with_mfa
from tests.memberships.test_memberships import here, join, make_user  # noqa: F401 (here is a fixture)

pytestmark = pytest.mark.django_db

D = datetime.date
HOME = "wagtailadmin_home"
ARRANGE = "open_ams_reports:dashboard"


@pytest.fixture
def clerk():
    return make_user("clerk", "executive")


@pytest.fixture
def regular():
    return MembershipType.objects.create(code="regular", label="Regular")


def person(given: str, family: str) -> Person:
    return Person.objects.create(given_name=given, family_name=family)


def ids(user) -> list[str]:
    return [e.id for e in dashboard.entries(user) if not e.hidden]


def tile_context(user, key: str) -> dict:
    tile = next(t for t in dashboard.tiles() if t.key == key)
    report = Report.objects.get(standard_key=tile.report)
    return dashboard._report_context(SimpleNamespace(user=user), report, tile.show, tile.compare)


def test_every_report_tile_shows_a_registered_standard_report():
    keys = {s.key for s in standard.standard_reports()}
    report_tiles = [t for t in dashboard.tiles() if t.report]
    assert len(report_tiles) >= 5
    assert all(t.report in keys for t in report_tiles)


def test_a_tile_is_checked_when_registered():
    with pytest.raises(ValueError):
        Tile("a:b", "x", report="joins")
    with pytest.raises(ValueError):
        Tile("both", "x", report="joins", template="x.html")
    with pytest.raises(ValueError):
        Tile("neither", "x")
    with pytest.raises(ValueError):
        dashboard.register_tile(Tile("joins", "again", report="joins"))


def test_the_same_day_last_year_keeps_to_the_month():
    assert same_day_last_year(D(2026, 11, 28)) == D(2025, 11, 28)
    assert same_day_last_year(D(2028, 2, 29)) == D(2027, 2, 28)


def test_staff_see_the_standard_tiles_in_order(here, clerk):  # noqa: F811
    shown = ids(clerk)
    assert shown[:2] == ["needs-attention", "members-by-status-and-type"]
    assert {"joins", "drops", "renewals", "requirements-at-risk", "favourite-reports", "my-tasks"} <= set(shown)


def test_a_user_who_may_not_see_memberships_gets_no_membership_tiles(here):  # noqa: F811
    reader = make_user("reader")
    reader.user_permissions.add(Permission.objects.get(codename="view_report"))
    shown = ids(type(reader).objects.get(pk=reader.pk))
    assert "favourite-reports" in shown
    assert not {"members-by-status-and-type", "joins", "drops", "renewals"} & set(shown)


def test_joins_this_year_compare_with_the_same_day_last_year(here, clerk, regular):  # noqa: F811
    today = association_today()
    last_year = same_day_last_year(today)
    join(regular, person("Ada", "Quill"), today)
    join(regular, person("Ben", "Rook"), last_year)
    join(regular, person("Cy", "Moss"), last_year + datetime.timedelta(days=1))  # after the same day: not counted
    context = tile_context(clerk, "joins")
    assert (context["count"], context["last_year"], context["change"]) == (1, 1, 0)
    assert context["url"] == reverse("open_ams_reports:report", args=[context["report"].pk])


def test_renewals_count_terms_granted_as_renewals_this_year(here, clerk, regular):  # noqa: F811
    membership = join(regular, person("Ada", "Quill"), D(2020, 1, 1))
    MembershipTerm.objects.create(
        membership=membership, start_date=D(2020, 1, 1), end_date=D(2020, 12, 31), granted=MembershipTerm.Granted.JOIN
    )
    MembershipTerm.objects.create(
        membership=membership, start_date=D(2021, 1, 1), end_date=D(2021, 12, 31),
        granted=MembershipTerm.Granted.RENEWAL,
    )  # fmt: skip
    assert tile_context(clerk, "renewals")["count"] == 1


def test_members_by_status_and_type_is_a_table_linked_to_its_rows(here, clerk, regular):  # noqa: F811
    join(regular, person("Ada", "Quill"), D(2025, 1, 10))
    join(regular, person("Ben", "Rook"), D(2025, 3, 5), status=Status.LAPSED, ended_on=D(2026, 6, 1))
    context = tile_context(clerk, "members-by-status-and-type")
    leaves = [r for r in context["rows"] if r["kind"] == "row"]
    assert len(leaves) == 2 and all(r["drill_json"] for r in leaves)
    assert context["drill_url"].endswith("/drill/")
    assert {r["label"] for r in leaves} == {"Active", "Lapsed"}  # the outer group only, named, no subtotals
    assert [r["kind"] for r in context["rows"]] == ["row", "row"]


def test_the_renewals_tile_says_what_it_counts(here, clerk):  # noqa: F811
    assert "terms" in str(next(t for t in dashboard.tiles() if t.key == "renewals").note)


def test_a_slow_tile_links_to_its_report_instead(here, clerk, monkeypatch):  # noqa: F811
    def slow(*args, **kwargs):
        raise engine.TimedOut

    monkeypatch.setattr(engine, "count", slow)
    context = tile_context(clerk, "joins")
    assert "count" not in context and "too long" in context["refused"]


def test_a_tile_whose_report_no_longer_fits_says_so(here, clerk):  # noqa: F811
    Report.objects.filter(standard_key="joins").update(problem="The field joined_on is gone.")
    assert tile_context(clerk, "joins")["refused"] == "The field joined_on is gone."


def test_staff_hide_reorder_add_and_remove_tiles(here, clerk):  # noqa: F811
    first, second = ids(clerk)[:2]
    assert dashboard.change(clerk, "down", first)
    assert ids(clerk)[:2] == [second, first]
    assert dashboard.change(clerk, "hide", "drops")
    assert "drops" not in ids(clerk)
    assert dashboard.change(clerk, "show", "drops")
    assert "drops" in ids(clerk)

    roster = Report.objects.get(standard_key="active-roster")
    assert dashboard.change(clerk, "add", str(roster.pk))
    assert ids(clerk)[-1] == f"report:{roster.pk}"
    assert not dashboard.change(clerk, "add", str(roster.pk))  # already there
    assert not dashboard.change(clerk, "remove", "drops")  # only added tiles are removed
    assert dashboard.change(clerk, "remove", f"report:{roster.pk}")
    assert f"report:{roster.pk}" not in ids(clerk)

    assert dashboard.change(clerk, "reset", "")
    assert not DashboardLayout.objects.filter(user=clerk).exists()
    assert ids(clerk)[:2] == [first, second]


def test_a_report_the_user_cannot_see_is_not_added(here, clerk):  # noqa: F811
    other = make_user("other", "executive")
    definition = Report.objects.get(standard_key="joins").definition
    private = Report.objects.create(name="Mine", owner=other, sharing=Sharing.PRIVATE, definition=definition)
    assert not dashboard.change(clerk, "add", str(private.pk))
    assert not dashboard.change(clerk, "add", "nonsense")
    # and a report later unshared drops off the dashboard it was added to
    private.sharing = Sharing.STAFF
    private.save()
    assert dashboard.change(clerk, "add", str(private.pk))
    private.sharing = Sharing.PRIVATE
    private.save()
    assert f"report:{private.pk}" not in ids(clerk)


def test_a_new_tile_shows_after_the_users_own_order(here, clerk, monkeypatch):  # noqa: F811
    dashboard.change(clerk, "hide", "drops")
    monkeypatch.setitem(dashboard._tiles, "late", Tile("late", "Late", report="active-roster", order=1))
    assert ids(clerk)[-1] == "late"


def test_the_home_page_shows_the_tiles_and_the_arrange_screen_changes_them(client, here, clerk, regular):  # noqa: F811
    join(regular, person("Ada", "Quill"), association_today())
    client.force_login(with_mfa(clerk))
    home = client.get(reverse(HOME))
    assert home.status_code == 200
    joins = f"Joins in {association_today().year}".encode()
    assert joins in home.content and b"Members by status and type" in home.content
    assert b"reports/dashboard.css" in home.content

    arrange = client.get(reverse(ARRANGE))
    assert arrange.status_code == 200 and f"Renewals in {association_today().year}".encode() in arrange.content
    client.post(reverse(ARRANGE), {"action": "hide", "item": "joins"})
    assert joins not in client.get(reverse(HOME)).content

    roster = Report.objects.get(standard_key="active-roster")
    response = client.post(reverse(ARRANGE), {"action": "add", "item": str(roster.pk), "next": "report"})
    assert response.url == reverse("open_ams_reports:report", args=[roster.pk])
    assert b"Active roster" in client.get(reverse(HOME)).content


def test_year_tiles_follow_the_operating_year(here, clerk, regular, monkeypatch):  # noqa: F811
    """#99, D-0177: with a year starting on 1 July, the joins tile counts from 1 July and compares with the same part
    of the year before; its label names the year and the tile shows its dates."""
    today = D(2026, 11, 28)
    monkeypatch.setattr(dashboard, "association_today", lambda: today)
    monkeypatch.setattr(years, "today", lambda: today)
    join(regular, person("Ada", "Quill"), D(2026, 7, 1))
    join(regular, person("Ben", "Rook"), D(2026, 6, 30))  # the year before
    join(regular, person("Cy", "Moss"), D(2025, 7, 1))
    join(regular, person("Di", "Lark"), D(2025, 6, 30))  # two years before
    join(regular, person("Ed", "Fern"), D(2025, 11, 29))  # after the same day last year
    with override_settings(OPERATING_YEAR_START=(7, 1)):
        context = tile_context(clerk, "joins")
        labels = {e.id: e.label for e in dashboard.entries(clerk)}
    assert (context["count"], context["last_year"]) == (1, 1)
    assert context["year"] == "2026\u201327 (July 1, 2026 to June 30, 2027)"
    assert labels["joins"] == "Joins in 2026\u201327"
    context = tile_context(clerk, "joins")  # the calendar year again
    assert (context["count"], context["last_year"]) == (2, 2)
    assert {e.id: e.label for e in dashboard.entries(clerk)}["renewals"] == "Renewals in 2026"
