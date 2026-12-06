# SPDX-License-Identifier: AGPL-3.0-or-later
"""Staff screens that add memberships and terms by hand and correct a term (#182), from the member page and the
organization page. Forms are posted with CSRF checks on (#119). Names are invented."""

import datetime

import pytest
from django.test import override_settings
from django.urls import reverse

from open_ams.memberships.models import EligibilityRule, Membership, MembershipTerm, MembershipType, TermRule
from open_ams.people.models import Organization, Person
from tests.people.test_staff_edit import post, staff_client

pytestmark = pytest.mark.django_db

D = datetime.date


@pytest.fixture
def here() -> Organization:
    association = Organization.objects.create(name="Riverbend Area Association", kind=Organization.Kind.ASSOCIATION)
    with override_settings(ASSOCIATION_UUID=association.uuid):
        yield association


@pytest.fixture
def ada() -> Person:
    return Person.objects.create(given_name="Ada", family_name="Quill", birth_date=D(1990, 5, 20))


@pytest.fixture
def regular() -> MembershipType:
    return MembershipType.objects.create(code="regular", label="Regular", term_rule=TermRule.ANNIVERSARY)


def test_add_a_membership_from_the_member_page(here, ada, regular):
    client = staff_client("membership")
    page = client.get(reverse("open_ams_people:member", args=[ada.pk])).text
    url = reverse("open_ams_memberships:add_for_person", args=[ada.pk])
    assert url in page
    done = post(client, url, {"type": regular.pk, "status": "active", "joined_on": "2026-03-05"})
    assert done.status_code == 302 and done.url == reverse("open_ams_people:member", args=[ada.pk])
    term = Membership.objects.get(person=ada).terms.get()
    assert (term.start_date, term.end_date) == (D(2026, 3, 5), D(2027, 3, 4))


def test_a_failed_check_shows_warnings_and_a_note_goes_ahead(here, ada, regular):
    EligibilityRule.objects.create(membership_type=regular, check_key="minimum_age", number=60)
    client = staff_client("membership")
    url = reverse("open_ams_memberships:add_for_person", args=[ada.pk])
    values = {"type": regular.pk, "status": "active", "joined_on": "2026-03-05"}
    refused = post(client, url, values)
    assert refused.status_code == 200 and "give a note to go ahead" in refused.text
    assert not Membership.objects.exists()
    done = post(client, url, {**values, "note": "Board approved the exception."})
    assert done.status_code == 302
    assert Membership.objects.get().terms.get().note == "Board approved the exception."


def test_add_and_correct_a_term(here, ada, regular):
    client = staff_client("membership")
    post(
        client,
        reverse("open_ams_memberships:add_for_person", args=[ada.pk]),
        {"type": regular.pk, "status": "active", "joined_on": "2026-03-05"},
    )
    membership = Membership.objects.get()
    page = client.get(reverse("open_ams_people:member", args=[ada.pk])).text
    add_url = reverse("open_ams_memberships:term_add", args=[membership.pk])
    assert add_url in page
    done = post(client, add_url, {"granted": "renewal", "start_date": "2027-03-05"})
    assert done.status_code == 302
    latest = membership.terms.order_by("-start_date").first()
    assert (latest.granted, latest.end_date) == (MembershipTerm.Granted.RENEWAL, D(2028, 3, 4))
    edit_url = reverse("open_ams_memberships:term_edit", args=[latest.pk])
    assert edit_url in client.get(reverse("open_ams_people:member", args=[ada.pk])).text
    done = post(client, edit_url, {"start_date": "2027-03-05", "end_date": "2027-12-31", "note": "Short year."})
    assert done.status_code == 302
    latest.refresh_from_db()
    assert (latest.end_date, latest.note) == (D(2027, 12, 31), "Short year.")
    overlapping = post(client, edit_url, {"start_date": "2026-06-01", "end_date": "2027-12-31", "note": ""})
    assert overlapping.status_code == 200
    latest.refresh_from_db()
    assert latest.start_date == D(2027, 3, 5)


def test_an_organization_gets_a_membership_from_its_page(here, regular):
    regular.holder_kind = "organization"
    regular.save()
    firm = Organization.objects.create(name="Larkspur Realty", kind=Organization.Kind.COMPANY)
    client = staff_client("membership")
    page = client.get(reverse("open_ams_people:organization", args=[firm.pk])).text
    url = reverse("open_ams_memberships:add_for_organization", args=[firm.pk])
    assert url in page
    done = post(client, url, {"type": regular.pk, "status": "provisional", "joined_on": "2026-03-05"})
    assert done.status_code == 302 and done.url == reverse("open_ams_people:organization", args=[firm.pk])
    assert Membership.objects.get(organization=firm).status == "provisional"


def test_read_only_staff_see_no_links_and_cannot_add(here, ada, regular):
    client = staff_client("read_only", name="viewer")
    page = client.get(reverse("open_ams_people:member", args=[ada.pk])).text
    url = reverse("open_ams_memberships:add_for_person", args=[ada.pk])
    assert url not in page
    client.get(url)
    client.post(url, {"type": regular.pk, "status": "active", "joined_on": "2026-03-05"})
    assert not Membership.objects.exists()
