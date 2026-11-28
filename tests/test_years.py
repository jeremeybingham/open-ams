# SPDX-License-Identifier: AGPL-3.0-or-later
"""The operating (fiscal) year (#99, D-0177): the setting, the year holding a day, its name and span."""

import datetime

import pytest
from django.test import override_settings

from open_ams import years
from tests.test_scaffold import load_settings

D = datetime.date


def year_of(start: tuple[int, int], day: datetime.date, back: int = 0) -> tuple[datetime.date, datetime.date]:
    with override_settings(OPERATING_YEAR_START=start):
        return years.operating_year(day, back)


def test_the_default_is_the_calendar_year():
    assert year_of((1, 1), D(2026, 6, 15)) == (D(2026, 1, 1), D(2026, 12, 31))
    assert year_of((1, 1), D(2026, 1, 1), back=1) == (D(2025, 1, 1), D(2025, 12, 31))


@pytest.mark.parametrize(
    ("day", "expected"),
    [
        (D(2026, 6, 30), (D(2025, 7, 1), D(2026, 6, 30))),
        (D(2026, 7, 1), (D(2026, 7, 1), D(2027, 6, 30))),
        (D(2027, 1, 1), (D(2026, 7, 1), D(2027, 6, 30))),
    ],
)
def test_a_year_starting_on_1_july(day, expected):
    assert year_of((7, 1), day) == expected


def test_last_year_is_the_one_before():
    assert year_of((7, 1), D(2026, 11, 28), back=1) == (D(2025, 7, 1), D(2026, 6, 30))


@pytest.mark.parametrize(
    ("day", "expected"),
    [
        (D(2027, 2, 27), (D(2026, 2, 28), D(2027, 2, 27))),  # 2026 is not a leap year: it starts on 28 February
        (D(2027, 2, 28), (D(2027, 2, 28), D(2028, 2, 28))),  # nor 2027; the next one starts on the 29th
        (D(2028, 2, 28), (D(2027, 2, 28), D(2028, 2, 28))),
        (D(2028, 2, 29), (D(2028, 2, 29), D(2029, 2, 27))),
        (D(2029, 2, 27), (D(2028, 2, 29), D(2029, 2, 27))),
    ],
)
def test_a_year_starting_on_29_february(day, expected):
    assert year_of((2, 29), day) == expected


@pytest.mark.parametrize(
    ("start", "day", "expected"),
    [
        ((1, 31), D(2026, 1, 30), (D(2025, 1, 31), D(2026, 1, 30))),
        ((1, 31), D(2026, 1, 31), (D(2026, 1, 31), D(2027, 1, 30))),
        ((4, 30), D(2026, 5, 1), (D(2026, 4, 30), D(2027, 4, 29))),
        ((12, 31), D(2026, 12, 30), (D(2025, 12, 31), D(2026, 12, 30))),
        ((12, 31), D(2026, 12, 31), (D(2026, 12, 31), D(2027, 12, 30))),
    ],
)
def test_a_year_starting_on_the_last_day_of_a_month(start, day, expected):
    assert year_of(start, day) == expected


def test_years_follow_each_other_without_gaps():
    for start in [(1, 1), (2, 29), (3, 1), (7, 1), (12, 31)]:
        with override_settings(OPERATING_YEAR_START=start):
            day = D(2025, 1, 1)
            first, last = years.operating_year(day)
            while day < D(2033, 1, 1):
                assert first <= day <= last
                if day == last:
                    following = years.operating_year(day + datetime.timedelta(days=1))
                    assert following[0] == last + datetime.timedelta(days=1)
                    first, last = following
                day += datetime.timedelta(days=1)


def test_names_and_spans():
    assert years.name(D(2026, 1, 1)) == "2026"
    assert years.name(D(2026, 7, 1)) == "2026\u201327"
    assert years.name(D(2099, 7, 1)) == "2099\u20132100"
    with override_settings(LANGUAGE_CODE="en-us"):
        assert years.span(D(2026, 7, 1), D(2027, 6, 30)) == "2026\u201327 (July 1, 2026 to June 30, 2027)"


@pytest.mark.parametrize("value", ["07-01", "7-1", "02-29", "12-31"])
def test_good_starts_are_taken(value):
    result = load_settings({"DEBUG": "1", "DATABASE_URL": "postgres://u:p@localhost/db",
                            "OPEN_AMS_OPERATING_YEAR_START": value})  # fmt: skip
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("value", ["July", "13-01", "02-30", "04-31", "2026-07-01", "07"])
def test_bad_starts_are_refused(value):
    result = load_settings({"DEBUG": "1", "DATABASE_URL": "postgres://u:p@localhost/db",
                            "OPEN_AMS_OPERATING_YEAR_START": value})  # fmt: skip
    assert result.returncode != 0
    assert "OPEN_AMS_OPERATING_YEAR_START must be a month and day" in result.stderr
