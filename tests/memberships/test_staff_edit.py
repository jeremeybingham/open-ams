# SPDX-License-Identifier: AGPL-3.0-or-later
"""Staff screens that add memberships and terms by hand and correct a term (#182), from the member page and the
organization page. Forms are posted with CSRF checks on (#119). Names are invented."""

import datetime

import pytest
from django.test import override_settings
from django.urls import reverse

from open_ams.memberships.models import (
    EligibilityRule,
    HolderKind,
    Membership,
    MembershipTerm,
    MembershipType,
    Status,
    TermRule,
    association_today,
)
from open_ams.memberships.terms import next_term_dates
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


def test_renew_opens_the_next_term_filled_in(here, ada, regular):
    today = association_today()
    client = staff_client("membership")
    add = reverse("open_ams_memberships:add_for_person", args=[ada.pk])
    post(client, add, {"type": regular.pk, "status": "active", "joined_on": today})
    membership = Membership.objects.get()
    url = reverse("open_ams_memberships:renew", args=[membership.pk])
    assert url in client.get(reverse("open_ams_people:member", args=[ada.pk])).text
    form = client.get(url).context["form"]
    start, end = next_term_dates(membership)
    assert (form["granted"].value(), form["start_date"].value(), form["end_date"].value()) == ("renewal", start, end)
    assert post(client, url, {"granted": "renewal", "start_date": start, "end_date": end}).status_code == 302
    assert membership.latest_term().granted == MembershipTerm.Granted.RENEWAL
    Membership.objects.filter(pk=membership.pk).update(status=Status.LAPSED, ended_on=today)
    assert url not in client.get(reverse("open_ams_people:member", args=[ada.pk])).text


def test_an_ended_term_is_saved_only_after_a_confirmation(here, ada, regular):
    client = staff_client("membership")
    url = reverse("open_ams_memberships:add_for_person", args=[ada.pk])
    joined = association_today() - datetime.timedelta(days=800)
    values = {"type": regular.pk, "status": "active", "joined_on": joined}
    warned = post(client, url, values)
    assert warned.status_code == 200 and "daily job" in warned.text and "confirm_ended" in warned.text
    assert not Membership.objects.exists()
    assert post(client, url, {**values, "confirm_ended": "on"}).status_code == 302
    membership = Membership.objects.get()
    assert membership.status == Status.ACTIVE

    # A back-filled term that still leaves the membership over is warned about too; a current one is not.
    add_url = reverse("open_ams_memberships:term_add", args=[membership.pk])
    start, _end = next_term_dates(membership)
    over = {"granted": "staff", "start_date": start, "end_date": start + datetime.timedelta(days=30)}
    assert "daily job" in post(client, add_url, over).text
    assert membership.terms.count() == 1
    current = {"granted": "renewal", "start_date": start, "end_date": association_today()}
    assert post(client, add_url, current).status_code == 302

    # Cutting the latest term short so that it is over warns as well.
    latest = membership.latest_term()
    edit_url = reverse("open_ams_memberships:term_edit", args=[latest.pk])
    short = {"start_date": latest.start_date, "end_date": latest.start_date + datetime.timedelta(days=1)}
    assert "daily job" in post(client, edit_url, short).text
    latest.refresh_from_db()
    assert latest.end_date == association_today()


def test_a_term_in_its_grace_period_needs_no_confirmation(here, ada, regular):
    client = staff_client("membership")
    url = reverse("open_ams_memberships:add_for_person", args=[ada.pk])
    values = {"type": regular.pk, "status": "active", "joined_on": association_today() - datetime.timedelta(days=370)}
    values["term_end"] = association_today() - datetime.timedelta(days=regular.grace_days)
    assert post(client, url, values).status_code == 302


def test_start_an_application_says_why_there_is_no_type(here, ada):
    client = staff_client("membership")
    url = reverse("open_ams_memberships:application_type", args=[ada.pk])
    assert "no active membership type yet" in client.get(url).text
    firm = MembershipType.objects.create(code="firm", label="Firm", holder_kind=HolderKind.ORGANIZATION)
    assert "can be held by a person" in client.get(url).text
    firm.delete()
    regular = MembershipType.objects.create(code="regular", label="Regular")
    Membership.objects.create(
        person=ada, type=regular, association=here, status=Status.ACTIVE, joined_on=association_today()
    )
    assert "already holds, or has applied for" in client.get(url).text
    executive = staff_client("executive", name="chief")
    assert reverse("membership_types:index") in executive.get(url).text


def test_a_type_without_online_applications_offers_only_submitting(here, ada, regular):
    client = staff_client("membership")
    step_one = client.get(reverse("open_ams_memberships:application_type", args=[ada.pk])).text
    assert "None of these types takes online" in step_one
    page = client.get(reverse("open_ams_memberships:application_start", args=[ada.pk, regular.code]))
    assert "takes no online applications" in page.text
    assert [value for value, _label in page.context["form"].fields["mode"].choices] == ["submit"]


def test_the_types_list_shows_active_as_yes_or_no(regular):
    """Wagtail's tick reads out "True"; ours reads "Yes" or "No" (#213)."""
    MembershipType.objects.create(code="retired", label="Retired", active=False)
    client = staff_client("executive")
    page = client.get(reverse("membership_types:index")).text
    assert ">True<" not in page.replace(" ", "").replace("\n", "")
    cells = page.replace("\n", "").replace(" ", "")
    assert "Yes</span>" in cells and "No</span>" in cells
