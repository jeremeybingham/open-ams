# SPDX-License-Identifier: AGPL-3.0-or-later
"""The people module's background jobs (D-0019)."""

from open_ams.jobs import schedule, task
from open_ams.people.duplicates import flag_duplicates
from open_ams.people.models import Person


@schedule("0 3 * * *", name="open_ams.people.find_duplicates")
def find_duplicates() -> None:
    """Every night: run the matching rules over everyone and flag new likely duplicates for staff (D-0030)."""
    flag_duplicates()


@task(name="open_ams.people.find_duplicates_of")
def find_duplicates_of(person_id: int) -> None:
    """Check one person against everyone (after an import or a new record)."""
    person = Person.objects.filter(pk=person_id).first()
    if person is not None:
        flag_duplicates(person)
