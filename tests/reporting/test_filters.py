# SPDX-License-Identifier: AGPL-3.0-or-later
"""The filter language shared by saved lists and reports (#77, D-0071, D-0170): checking definitions, operators,
groups, relations to several rows and relative dates. Names are invented."""

import datetime

import pytest
from django.test import override_settings

from open_ams import years
from open_ams.memberships.models import Membership, MembershipType, Status, TermRule
from open_ams.people.models import Organization, Person
from open_ams.reporting import filters
from open_ams.reporting.filters import FilterError
from open_ams.requirements.models import CycleKind, RequirementRule

pytestmark = pytest.mark.django_db

D = datetime.date
TODAY = D(2026, 6, 15)


def definition(*conditions, match="all") -> dict:
    return {"version": 1, "filter": {match: list(conditions)}}


def people(found) -> set[str]:
    return set(found.values_list("given_name", flat=True))


def run(*conditions, match="all", today=TODAY) -> set[str]:
    return people(filters.apply(Person.objects.all(), "people", definition(*conditions, match=match), today=today))


@pytest.fixture
def folk():
    ada = Person.objects.create(given_name="Ada", family_name="Quill", birth_date=D(1980, 6, 15))
    ben = Person.objects.create(given_name="Ben", family_name="Rook", birth_date=D(1990, 1, 2))
    cal = Person.objects.create(given_name="Cal", family_name="Quarry")
    return ada, ben, cal


# --- checking ---


def test_an_empty_filter_finds_every_row(folk):
    assert filters.normalize(filters.empty(), "people") == {"version": 1, "filter": {"all": []}}
    assert run() == {"Ada", "Ben", "Cal"}


@pytest.mark.parametrize(
    "bad",
    [
        "not a dict",
        {"version": 2, "filter": {"all": []}},
        definition({"field": "nope", "op": "eq", "value": "x"}),
        definition({"field": "given_name", "op": "gt", "value": "x"}),  # no "more than" for text
        definition({"field": "birth_date", "op": "on", "value": "31/01/2026"}),
        definition({"field": "birth_date", "op": "on", "value": {"relative": "someday"}}),
        definition({"field": "birth_date", "op": "on", "value": {"relative": "last_days", "arg": "x"}}),
        definition({"field": "given_name", "op": "eq"}),
        definition({"field": "given_name", "op": "between", "value": ["a"]}),
    ],
)
def test_bad_definitions_are_refused(bad):
    with pytest.raises(FilterError):
        filters.normalize(bad, "people")


def test_too_many_conditions_or_too_deep_groups_are_refused():
    many = [{"field": "given_name", "op": "eq", "value": "x"}] * (filters.MAX_CONDITIONS + 1)
    with pytest.raises(FilterError):
        filters.normalize(definition(*many), "people")
    node: dict = {"field": "given_name", "op": "eq", "value": "x"}
    for _ in range(filters.MAX_DEPTH + 1):
        node = {"all": [node]}
    with pytest.raises(FilterError):
        filters.normalize({"version": 1, "filter": node}, "people")


def test_normalize_gives_canonical_values_and_paths():
    found = filters.normalize(
        definition(
            {"field": "birth_date", "op": "between", "value": ["2026-01-01", "2026-12-31"]},
            {"any": [{"field": "memberships.status", "op": "in", "value": ["active", "lapsed"]}]},
        ),
        "people",
    )
    assert filters.paths(found) == ["birth_date", "memberships.status"]
    assert [c["field"] for c in filters.conditions(found)] == ["birth_date", "memberships.status"]


def test_operators_follow_the_field_type():
    from open_ams.reporting import FieldType

    text = {o.key for o in filters.operators_for(FieldType.TEXT)}
    dates = {o.key for o in filters.operators_for(FieldType.DATE)}
    assert "contains" in text and "before" not in text
    assert {"before", "on", "between"} <= dates and "contains" not in dates


# --- matching ---


def test_text_operators(folk):
    assert run({"field": "family_name", "op": "starts_with", "value": "qu"}) == {"Ada", "Cal"}
    assert run({"field": "family_name", "op": "contains", "value": "OOK"}) == {"Ben"}
    assert run({"field": "given_name", "op": "in", "value": ["Ada", "Cal"]}) == {"Ada", "Cal"}
    assert run({"field": "given_name", "op": "not_in", "value": ["Ada"]}) == {"Ben", "Cal"}
    assert run({"field": "given_name", "op": "ne", "value": "Ada"}) == {"Ben", "Cal"}


def test_empty_and_dates(folk):
    assert run({"field": "birth_date", "op": "empty"}) == {"Cal"}
    assert run({"field": "birth_date", "op": "before", "value": "1985-01-01"}) == {"Ada"}
    assert run({"field": "birth_date", "op": "on_or_after", "value": "1980-06-15"}) == {"Ada", "Ben"}
    assert run({"field": "birth_date", "op": "between", "value": ["1985-01-01", "1995-01-01"]}) == {"Ben"}


def test_any_and_groups(folk):
    ada_or_ben = [
        {"field": "given_name", "op": "eq", "value": "Ada"},
        {"field": "given_name", "op": "eq", "value": "Ben"},
    ]
    assert run(*ada_or_ben, match="any") == {"Ada", "Ben"}
    assert run(*ada_or_ben) == set()
    assert run({"field": "family_name", "op": "starts_with", "value": "Q"}, {"any": ada_or_ben}) == {"Ada"}


def test_relative_dates_resolve_on_the_day_the_filter_runs(folk):
    Person.objects.filter(given_name="Ben").update(birth_date=TODAY - datetime.timedelta(days=10))
    last_30 = {"field": "birth_date", "op": "on", "value": {"relative": "last_days", "arg": 30}}
    assert run(last_30) == {"Ben"}
    assert run(last_30, today=TODAY + datetime.timedelta(days=60)) == set()
    assert run({"field": "birth_date", "op": "on", "value": {"relative": "this_month"}}) == {"Ben"}
    assert run({"field": "birth_date", "op": "after", "value": {"relative": "today"}}) == set()


def test_date_times_compare_by_day_in_the_association_time_zone(folk, settings):
    settings.ASSOCIATION_TIME_ZONE = "America/Chicago"
    late = datetime.datetime(2026, 6, 15, 3, 0, tzinfo=datetime.UTC)  # 14 June, 22:00 in Chicago
    Person.objects.filter(given_name="Ada").update(created_at=late)
    assert "Ada" in run({"field": "created_at", "op": "on", "value": "2026-06-14"})
    assert "Ada" not in run({"field": "created_at", "op": "on", "value": "2026-06-15"})


# --- relations to several rows ---


@pytest.fixture
def here():
    return Organization.objects.create(name="Riverbend Area Association", kind=Organization.Kind.ASSOCIATION)


def test_one_related_row_must_match_every_condition_in_a_group(folk, here):
    ada, ben, _cal = folk
    regular = MembershipType.objects.create(code="regular", label="Regular")
    other = MembershipType.objects.create(code="other", label="Other")
    Membership.objects.create(type=regular, person=ada, association=here, joined_on=D(2020, 1, 1), status=Status.ACTIVE)
    Membership.objects.create(type=other, person=ben, association=here, joined_on=D(2020, 1, 1), status=Status.ACTIVE)
    Membership.objects.create(type=regular, person=ben, association=here, joined_on=D(2020, 1, 1), status=Status.LAPSED)
    active_regular = [
        {"field": "memberships.type_code", "op": "eq", "value": "regular"},
        {"field": "memberships.status", "op": "eq", "value": "active"},
    ]
    assert run(*active_regular) == {"Ada"}  # Ben has an active one and a regular one, not an active regular one
    assert run({"field": "memberships.status", "op": "eq", "value": "lapsed"}) == {"Ben"}
    found = filters.apply(Person.objects.all(), "people", definition(active_regular[1]), today=TODAY)
    assert found.count() == 2  # one row per person, however many memberships match


# --- relative dates registered by modules ---


def test_this_membership_year_of_a_calendar_type(folk):
    MembershipType.objects.create(
        code="regular", label="Regular", term_rule=TermRule.CALENDAR, renewal_month=7, renewal_day=1
    )
    assert filters.date_range({"relative": "membership_year", "arg": "regular"}, TODAY) == (
        D(2025, 7, 1),
        D(2026, 6, 30),
    )
    assert filters.date_range({"relative": "membership_year", "arg": "regular"}, D(2026, 7, 1))[0] == D(2026, 7, 1)
    MembershipType.objects.create(code="yearly", label="Yearly", term_rule=TermRule.ANNIVERSARY)
    with pytest.raises(FilterError):
        filters.normalize(
            definition({"field": "birth_date", "op": "on", "value": {"relative": "membership_year", "arg": "yearly"}}),
            "people",
        )


def test_the_current_cycle_of_a_fixed_requirement():
    RequirementRule.objects.create(
        code="ce", label="Continuing education", rule_type="credit_hours", hours=12,
        cycle_kind=CycleKind.FIXED, cycle_months=24, cycle_starts_on=D(2025, 1, 1),
    )  # fmt: skip
    assert filters.date_range({"relative": "requirement_cycle", "arg": "ce"}, TODAY) == (D(2025, 1, 1), D(2026, 12, 31))
    with pytest.raises(FilterError):
        filters.date_range({"relative": "requirement_cycle", "arg": "missing"}, TODAY)


# --- calendar and operating years (#99, D-0177) ---


def test_calendar_years_stay_calendar_years_when_an_operating_year_is_set():
    with override_settings(OPERATING_YEAR_START=(7, 1)):
        assert filters.date_range({"relative": "this_year"}, TODAY) == (D(2026, 1, 1), D(2026, 12, 31))
        assert filters.date_range({"relative": "last_year"}, TODAY) == (D(2025, 1, 1), D(2025, 12, 31))


def test_operating_years_follow_the_setting():
    assert filters.date_range({"relative": "this_operating_year"}, TODAY) == (D(2026, 1, 1), D(2026, 12, 31))
    with override_settings(OPERATING_YEAR_START=(7, 1)):
        assert filters.date_range({"relative": "this_operating_year"}, TODAY) == (D(2025, 7, 1), D(2026, 6, 30))
        assert filters.date_range({"relative": "last_operating_year"}, TODAY) == (D(2024, 7, 1), D(2025, 6, 30))
    with override_settings(OPERATING_YEAR_START=(2, 29)):
        assert filters.date_range({"relative": "this_operating_year"}, D(2028, 2, 29)) == (
            D(2028, 2, 29),
            D(2029, 2, 27),
        )
        assert filters.date_range({"relative": "last_operating_year"}, D(2028, 2, 29)) == (
            D(2027, 2, 28),
            D(2028, 2, 28),
        )


def test_year_labels_show_the_dates_they_cover(monkeypatch):
    monkeypatch.setattr(years, "today", lambda: D(2026, 11, 28))
    labels = {r.key: str(r.label) for r in filters.relative_dates()}
    assert labels["this_year"].endswith("2026 (Jan. 1, 2026 to Dec. 31, 2026)")
    with override_settings(OPERATING_YEAR_START=(7, 1)):
        labels = {r.key: str(r.label) for r in filters.relative_dates()}
    assert labels["this_operating_year"] == "this operating year: 2026\u201327 (July 1, 2026 to June 30, 2027)"
    assert labels["last_operating_year"] == "last operating year: 2025\u201326 (July 1, 2025 to June 30, 2026)"


def test_a_fixed_requirement_cycle_can_follow_an_operating_year():
    """No "follows the operating year" option is needed: a fixed cycle of 12 months from its first day is one."""
    RequirementRule.objects.create(
        code="ce", label="Continuing education", rule_type="credit_hours", hours=12,
        cycle_kind=CycleKind.FIXED, cycle_months=12, cycle_starts_on=D(2024, 2, 29),
    )  # fmt: skip
    with override_settings(OPERATING_YEAR_START=(2, 29)):
        for day in (D(2026, 6, 15), D(2027, 2, 28), D(2028, 2, 28), D(2028, 2, 29)):
            assert filters.date_range({"relative": "requirement_cycle", "arg": "ce"}, day) == years.operating_year(day)
