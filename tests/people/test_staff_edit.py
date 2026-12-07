# SPDX-License-Identifier: AGPL-3.0-or-later
"""Staff screens that add and change people, organizations, contact points and relationships (#181). Forms are
posted with CSRF checks on (#119). Names and addresses are invented."""

import datetime

import pytest
from django.test import Client
from django.urls import reverse

from open_ams.people.models import (
    ContactType,
    DuplicatePair,
    EmailAddress,
    Organization,
    Person,
    Phone,
    Relationship,
    RelationshipRole,
)
from tests.people.test_staff_views import make_user

pytestmark = pytest.mark.django_db


@pytest.fixture
def ada() -> Person:
    return Person.objects.create(given_name="Ada", family_name="Quill", member_number="1001")


@pytest.fixture
def office() -> Organization:
    return Organization.objects.create(name="Quill Realty", kind=Organization.Kind.OFFICE)


def staff_client(*roles: str, name: str = "clerk") -> Client:
    client = Client(enforce_csrf_checks=True)
    client.force_login(make_user(name, *roles))
    return client


def post(client: Client, url: str, data: dict) -> object:
    """Open the form, then post it with the page's CSRF token."""
    page = client.get(url)
    assert page.status_code == 200, page.status_code
    token = page.text.split('name="csrfmiddlewaretoken" value="', 1)[1].split('"', 1)[0]
    return client.post(url, {"csrfmiddlewaretoken": token, **data})


def test_add_a_person_from_the_people_list(ada):
    client = staff_client("membership")
    listing = client.get(reverse("open_ams_people:list")).text
    assert reverse("open_ams_people:add") in listing
    assert reverse("open_ams_people:organization_add") in listing
    done = post(client, reverse("open_ams_people:add"), {"given_name": "Cora", "family_name": "Vance"})
    person = Person.objects.get(family_name="Vance")
    assert done.status_code == 302 and done.url == reverse("open_ams_people:member", args=[person.pk])


def test_adding_a_likely_duplicate_warns_and_flags(ada):
    client = staff_client("membership")
    done = post(client, reverse("open_ams_people:add"), {"given_name": "Ada", "family_name": "Quill"})
    assert done.status_code == 302
    assert DuplicatePair.objects.count() == 1
    page = client.get(done.url).text
    assert "may be a duplicate" in page


def test_edit_details_from_the_member_page(ada):
    client = staff_client("membership")
    member_page = client.get(reverse("open_ams_people:member", args=[ada.pk])).text
    edit_url = reverse("open_ams_people:edit", args=[ada.pk])
    assert edit_url in member_page
    done = post(client, edit_url, {"given_name": "Ada", "family_name": "Quill-Vance", "member_number": "1001"})
    assert done.status_code == 302
    assert Person.objects.get(pk=ada.pk).family_name == "Quill-Vance"


def test_the_form_shows_errors_and_saves_nothing(ada):
    client = staff_client("membership")
    page = post(client, reverse("open_ams_people:edit", args=[ada.pk]), {"given_name": "", "family_name": ""})
    assert page.status_code == 200
    assert Person.objects.get(pk=ada.pk).family_name == "Quill"


def test_a_read_only_role_gets_no_buttons_and_no_forms(ada):
    client = staff_client("read_only")
    member_page = client.get(reverse("open_ams_people:member", args=[ada.pk])).text
    assert reverse("open_ams_people:edit", args=[ada.pk]) not in member_page
    assert reverse("open_ams_people:add") not in client.get(reverse("open_ams_people:list")).text
    assert client.get(reverse("open_ams_people:edit", args=[ada.pk])).status_code != 200
    client.post(reverse("open_ams_people:edit", args=[ada.pk]), {"given_name": "X", "family_name": "Y"})
    assert Person.objects.get(pk=ada.pk).family_name == "Quill"


def test_add_edit_and_remove_a_contact_point(ada):
    client = staff_client("membership")
    add_url = reverse("open_ams_people:contact_add", args=["person", ada.pk, "phones"])
    page = client.get(reverse("open_ams_people:member", args=[ada.pk])).text
    assert add_url in page
    # Regression (#203): the buttons read "Add phones" and so on.
    for label in ("Add an email address", "Add a phone", "Add an address"):
        assert f">{label}</a>" in page
    mobile = ContactType.objects.get(kind="phone", code="mobile")
    done = post(client, add_url, {"number": "555-0100", "type": mobile.pk, "is_preferred": "on"})
    assert done.status_code == 302
    phone = Phone.objects.get(person=ada)
    assert phone.is_preferred
    done = post(
        client, reverse("open_ams_people:contact", args=["phones", phone.pk]), {"number": "555-0199", "type": mobile.pk}
    )
    assert done.status_code == 302 and Phone.objects.get(pk=phone.pk).number == "555-0199"
    done = post(client, reverse("open_ams_people:contact_remove", args=["phones", phone.pk]), {})
    assert done.status_code == 302 and not Phone.objects.exists()


def test_a_contact_point_of_an_organization(office):
    client = staff_client("membership")
    business = ContactType.objects.get(kind="email", code="business")
    add_url = reverse("open_ams_people:contact_add", args=["organization", office.pk, "email_addresses"])
    page = client.get(reverse("open_ams_people:organization", args=[office.pk])).text
    assert add_url in page and ">Add an email address</a>" in page
    done = post(client, add_url, {"email": "info@example.org", "type": business.pk})
    assert done.url == reverse("open_ams_people:organization", args=[office.pk])
    assert EmailAddress.objects.get().organization == office


def test_add_and_end_a_relationship(ada, office):
    client = staff_client("membership")
    add_url = reverse("open_ams_people:relationship_add", args=[ada.pk])
    page = client.get(add_url, {"q": "quill"}).text
    assert "Quill Realty" in page
    assert "Quill Realty" not in client.get(add_url, {"q": "nothing like it"}).text
    role = RelationshipRole.objects.get(code="employee")
    done = post(
        client,
        add_url,
        {"organization": office.pk, "role": role.pk, "start_date": "2025-01-01", "is_primary": "on"},
    )
    assert done.status_code == 302
    row = Relationship.objects.get()
    assert row.is_primary and row.start_date == datetime.date(2025, 1, 1)
    end_url = reverse("open_ams_people:relationship_end", args=[row.pk])
    assert end_url in client.get(reverse("open_ams_people:member", args=[ada.pk])).text
    done = post(client, end_url, {"end_date": "2026-01-31"})
    assert done.status_code == 302 and Relationship.objects.get().end_date == datetime.date(2026, 1, 31)


def test_organizations_list_page_add_and_edit(ada, office):
    Relationship.objects.create(person=ada, organization=office, role=RelationshipRole.objects.get(code="employee"))
    client = staff_client("membership")
    listing = client.get(reverse("open_ams_people:organizations"))
    assert listing.status_code == 200 and "Quill Realty" in listing.text
    found = client.get(reverse("open_ams_people:organizations_results"), {"q": "nothing"})
    assert "Quill Realty" not in found.text
    page = client.get(reverse("open_ams_people:organization", args=[office.pk])).text
    assert "Ada Quill" in page and reverse("open_ams_people:member", args=[ada.pk]) in page
    done = post(
        client,
        reverse("open_ams_people:organization_add"),
        {"name": "Quill North", "kind": "office", "parent": office.pk},
    )
    branch = Organization.objects.get(name="Quill North")
    assert done.url == reverse("open_ams_people:organization", args=[branch.pk]) and branch.parent == office
    assert "Quill North" in client.get(reverse("open_ams_people:organization", args=[office.pk])).text
    done = post(
        client,
        reverse("open_ams_people:organization_edit", args=[branch.pk]),
        {"name": "Quill Uptown", "kind": "office"},
    )
    assert Organization.objects.get(pk=branch.pk).name == "Quill Uptown"


def test_a_read_only_role_sees_organizations_but_adds_none(office):
    client = staff_client("read_only")
    assert client.get(reverse("open_ams_people:organizations")).status_code == 200
    assert reverse("open_ams_people:organization_add") not in client.get(reverse("open_ams_people:organizations")).text
    assert client.get(reverse("open_ams_people:organization_add")).status_code != 200


def test_add_a_person_from_the_organization_page(ada, office):
    """#202: relationships could only be added from the person's page."""
    client = staff_client("membership")
    search_url = reverse("open_ams_people:organization_person_search", args=[office.pk])
    assert search_url in client.get(reverse("open_ams_people:organization", args=[office.pk])).text
    add_url = reverse("open_ams_people:organization_person_add", args=[office.pk, ada.pk])
    for text in ("ada quill", "1001"):
        assert add_url in client.get(search_url, {"q": text}).text
    assert add_url not in client.get(search_url, {"q": "nobody"}).text
    assert add_url not in client.get(search_url).text
    role = RelationshipRole.objects.get(code="employee")
    done = post(client, add_url, {"role": role.pk, "start_date": "2026-01-05", "is_primary": "on"})
    assert done.status_code == 302 and done.url == reverse("open_ams_people:organization", args=[office.pk])
    row = Relationship.objects.get()
    assert (row.person, row.organization, row.role, row.is_primary) == (ada, office, role, True)
    assert row.start_date == datetime.date(2026, 1, 5)


def test_a_read_only_role_cannot_add_a_person_to_an_organization(ada, office):
    client = staff_client("read_only")
    search_url = reverse("open_ams_people:organization_person_search", args=[office.pk])
    assert search_url not in client.get(reverse("open_ams_people:organization", args=[office.pk])).text
    assert client.get(search_url).status_code == 302
    add_url = reverse("open_ams_people:organization_person_add", args=[office.pk, ada.pk])
    assert client.get(add_url).status_code == 302
    assert not Relationship.objects.exists()
