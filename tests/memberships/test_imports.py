# SPDX-License-Identifier: AGPL-3.0-or-later
"""The memberships importer (#182): people found by member number, UUID or email; historic statuses and end dates
kept as given; terms added as "imported"; the ready-made simple mapping. Names are invented."""

import datetime
import io

import pytest
from django.core.exceptions import ValidationError
from django.test import override_settings

from open_ams.imports import importer, service
from open_ams.imports.models import ImportRun
from open_ams.memberships.models import EligibilityRule, Membership, MembershipTerm, MembershipType, TermRule
from open_ams.people.models import Organization, Person
from open_ams.permissions import staff
from tests.memberships.test_memberships import make_user

pytestmark = pytest.mark.django_db

D = datetime.date


@pytest.fixture
def here() -> Organization:
    association = Organization.objects.create(name="Riverbend Area Association", kind=Organization.Kind.ASSOCIATION)
    with override_settings(ASSOCIATION_UUID=association.uuid):
        yield association


@pytest.fixture
def ada() -> Person:
    return Person.objects.create(given_name="Ada", family_name="Quill", member_number="1001", birth_date=D(2010, 1, 1))


@pytest.fixture
def regular() -> MembershipType:
    return MembershipType.objects.create(code="regular", label="Regular", term_rule=TermRule.ANNIVERSARY)


def run_import(clerk, text: str, mapping: str | dict = "simple_memberships", match_on: str | None = "type"):
    run = service.upload(io.BytesIO(text.encode()), "members.csv", importer="memberships", by=clerk)
    if isinstance(mapping, str):
        run = service.use_mapping(run, mapping, by=clerk)
    else:
        run = service.set_mapping(run, columns=mapping, match_on=match_on, by=clerk)
    service.start_test(run, by=clerk, queue=False)
    service.test_run(run.pk)
    run = ImportRun.objects.get(pk=run.pk)
    service.start_import(run, by=clerk, queue=False)
    service.run_import(run.pk)
    return ImportRun.objects.get(pk=run.pk)


HEADER = "Member number,Membership type,Status,Joined,Ended,Term start,Term end\n"


def test_the_simple_mapping_keeps_history_as_given(here, ada, regular):
    # An age check the member fails today: an import records what was, without checks.
    EligibilityRule.objects.create(membership_type=regular, check_key="minimum_age", number=60)
    clerk = staff(make_user("clerk", "membership"))
    text = HEADER + (
        "1001,regular,terminated,2015-02-01,2019-06-30,2018-02-01,2019-01-31\n"
        "1001,regular,active,2021-05-01,,2026-05-01,\n"
        "9999,regular,active,2021-05-01,,,\n"
        "1001,no_such,active,2021-05-01,,,\n"
        "1001,regular,unknown,2022-05-01,,,\n"
    )
    run = run_import(clerk, text)
    assert (run.counts["create"], run.counts["error"]) == (2, 3)
    old = Membership.objects.get(joined_on=D(2015, 2, 1))
    assert (old.status, old.ended_on) == ("terminated", D(2019, 6, 30))
    assert old.terms.get().granted == MembershipTerm.Granted.IMPORT
    current = Membership.objects.get(joined_on=D(2021, 5, 1))
    term = current.terms.get()
    assert (current.status, term.start_date, term.end_date) == ("active", D(2026, 5, 1), D(2027, 4, 30))


def test_a_second_run_adds_the_next_term_and_refuses_a_status_change(here, ada, regular):
    clerk = staff(make_user("clerk", "membership"))
    run_import(clerk, HEADER + "1001,regular,active,2021-05-01,,2025-05-01,2026-04-30\n")
    run = run_import(
        clerk,
        HEADER + "1001,regular,active,2021-05-01,,2026-05-01,2027-04-30\n"
        "1001,regular,lapsed,2021-05-01,,,\n"
        "1001,regular,,2021-05-01,,2026-05-01,2027-04-30\n",
    )
    assert (run.counts["update"], run.counts["error"], run.counts["unchanged"]) == (1, 1, 1)
    membership = Membership.objects.get()
    assert membership.status == "active" and membership.terms.count() == 2


def test_people_found_by_uuid_or_email_and_columns_checked(here, ada, regular):
    clerk = staff(make_user("clerk", "membership"))
    columns = {"Person": "person_uuid", "Type": "type", "Joined": "joined_on"}
    run = run_import(clerk, f"Person,Type,Joined\n{ada.uuid},regular,2024-01-01\n", columns)
    assert run.counts["create"] == 1 and Membership.objects.get().terms.count() == 0
    run = service.upload(io.BytesIO(b"Type,Joined\nregular,2024-01-01\n"), "x.csv", importer="memberships", by=clerk)
    with pytest.raises(ValidationError, match="finds the person"):
        service.set_mapping(run, columns={"Type": "type", "Joined": "joined_on"}, match_on=None, by=clerk)
    reader = staff(make_user("reader", "read_only"))
    assert importer("memberships").check_mapping(reader, ["member_number", "type"])
    assert importer("memberships").check_mapping(clerk, ["member_number", "type", "joined_on"]) == []
