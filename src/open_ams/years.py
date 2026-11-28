# SPDX-License-Identifier: AGPL-3.0-or-later
"""The operating (fiscal) year (D-0177): the year an association plans, reports and (from v0.3) bills by.

It starts each year on ``settings.OPERATING_YEAR_START`` (month, day; from ``OPEN_AMS_OPERATING_YEAR_START``, default
1 January, so it is the calendar year unless set). A start of 29 February falls on 28 February in other years. An
operating year is named by the calendar year it starts in: ``operating_year(day)`` returns its first and last day,
``name`` gives ``2026`` when it is the calendar year and ``2026-27`` (an en dash) otherwise, ``span`` the dates as well.
"""

import calendar
import datetime
import zoneinfo

from django.conf import settings
from django.utils.formats import date_format
from django.utils.translation import gettext as _

ONE_DAY = datetime.timedelta(days=1)
DASH = "\u2013"  # an en dash, between the years of a name


def start_of(year: int) -> datetime.date:
    """The first day of the operating year that starts in calendar year ``year``."""
    month, day = settings.OPERATING_YEAR_START
    return datetime.date(year, month, min(day, calendar.monthrange(year, month)[1]))


def operating_year(day: datetime.date, back: int = 0) -> tuple[datetime.date, datetime.date]:
    """The first and last day of the operating year holding ``day``, or of the one ``back`` years before it."""
    year = day.year if day >= start_of(day.year) else day.year - 1
    year -= back
    return start_of(year), start_of(year + 1) - ONE_DAY


def is_calendar_year() -> bool:
    return tuple(settings.OPERATING_YEAR_START) == (1, 1)


def name(start: datetime.date) -> str:
    """``2026`` for a calendar year, ``2026-27`` (an en dash) for one starting on another day, ``2099-2100`` across
    centuries."""
    if start.month == 1 and start.day == 1:
        return str(start.year)
    end = start.year + 1
    return f"{start.year}{DASH}{end % 100:02d}" if end % 100 else f"{start.year}{DASH}{end}"


def span(start: datetime.date, end: datetime.date) -> str:
    """The year's name with its dates: ``2026-27 (July 1, 2026 to June 30, 2027)`` in US English."""
    return _("%(name)s (%(start)s to %(end)s)") % {
        "name": name(start), "start": date_format(start, "DATE_FORMAT"), "end": date_format(end, "DATE_FORMAT"),
    }  # fmt: skip


def today() -> datetime.date:
    """Today's date where the association is (``ASSOCIATION_TIME_ZONE``, D-0021)."""
    return datetime.datetime.now(zoneinfo.ZoneInfo(settings.ASSOCIATION_TIME_ZONE)).date()


def current_span(back: int = 0) -> str:
    """The span of the operating year holding the association's today (or of the one ``back`` years before)."""
    return span(*operating_year(today(), back))
