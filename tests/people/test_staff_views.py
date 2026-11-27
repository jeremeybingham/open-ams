# SPDX-License-Identifier: AGPL-3.0-or-later
"""The staff-shell prototype's people screens (#22, D-0138): the member list and the member page inside the Wagtail
admin, the panel registry, scoping, field visibility and access records. Names and numbers are invented."""

import pytest
from django.contrib.auth.models import Group as Role
from django.urls import reverse

from open_ams.accounts.models import User
from open_ams.history.models import AccessRecord
from open_ams.people.merge import merge_people
from open_ams.people.models import Person
from open_ams.people.staff import MemberPanel, member_panels, register_member_panel
from open_ams.permissions import staff
from open_ams.permissions.models import Role as RoleRecord
from tests.helpers import with_mfa

pytestmark = pytest.mark.django_db


def make_user(name: str, *roles: str) -> User:
    user = User.objects.create_user(f"{name}@example.org", password="a long passphrase here")
    for role in roles:
        user.groups.add(Role.objects.get(role__starter=role))
    return with_mfa(User.objects.get(pk=user.pk))


@pytest.fixture
def ada() -> Person:
    return Person.objects.create(given_name="Ada", family_name="Quill", member_number="1001")


@pytest.fixture
def bram() -> Person:
    return Person.objects.create(given_name="Bram", family_name="Okafor")


def login(client, *roles: str, name: str = "clerk"):
    client.force_login(make_user(name, *roles))
    return client


def test_starter_roles_may_open_the_admin():
    for starter in ("executive", "membership", "accounting", "education", "read_only"):
        names = set(Role.objects.get(role__starter=starter).permissions.values_list("codename", flat=True))
        assert "access_admin" in names, starter


def test_the_list_shows_people_and_searches_names_and_numbers(client, ada, bram):
    login(client, "membership")
    page = client.get(reverse("open_ams_people:list"))
    assert page.status_code == 200
    assert b"Quill" in page.content and b"Okafor" in page.content
    found = client.get(reverse("open_ams_people:list_results"), {"q": "quil"})
    assert b"Quill" in found.content and b"Okafor" not in found.content
    found = client.get(reverse("open_ams_people:list_results"), {"q": "1001"})
    assert b"Quill" in found.content and b"Okafor" not in found.content


def test_the_members_filter(client, ada, bram):
    login(client, "membership")
    page = client.get(reverse("open_ams_people:list_results"), {"members": "with"})
    assert b"Quill" in page.content and b"Okafor" not in page.content
    page = client.get(reverse("open_ams_people:list_results"), {"members": "without"})
    assert b"Quill" not in page.content and b"Okafor" in page.content


def test_a_user_without_a_staff_role_is_kept_out(client, ada):
    login(client)
    assert client.get(reverse("open_ams_people:list")).status_code != 200
    assert client.get(reverse("open_ams_people:member", args=[ada.pk])).status_code != 200


def test_the_list_and_page_apply_record_scopes(client, ada):
    role = Role.objects.create(name="narrow")
    role.permissions.set(Role.objects.get(role__starter="membership").permissions.all())
    RoleRecord.objects.create(group=role, scopes=["no_such_scope"])  # an unknown scope matches nothing
    user = make_user("narrow")
    user.groups.add(role)
    client.force_login(user)
    assert b"Quill" not in client.get(reverse("open_ams_people:list")).content
    assert client.get(reverse("open_ams_people:member", args=[ada.pk])).status_code == 404


def test_the_member_page_shows_the_record_and_writes_an_access_record(client, ada):
    login(client, "membership")
    page = client.get(reverse("open_ams_people:member", args=[ada.pk]))
    assert page.status_code == 200
    assert b"Quill" in page.content and b"1001" in page.content
    assert b'id="tab-groups"' not in page.content  # the groups panel sits on the overview tab
    record = AccessRecord.objects.get(action="view", object_id=str(ada.pk))
    assert record.user.email == "clerk@example.org"


def test_birth_date_stays_off_the_page_until_switched_on(client, ada):
    login(client, "executive")
    page = client.get(reverse("open_ams_people:member", args=[ada.pk]))
    assert b"Date of birth" not in page.content and b"Birth date" not in page.content


def test_a_merged_record_redirects_to_the_survivor(client, ada, bram):
    merge_people(ada, bram, by=staff(make_user("boss", "executive")))
    login(client, "membership")
    response = client.get(reverse("open_ams_people:member", args=[bram.pk]))
    assert response.status_code == 302
    assert response["Location"] == reverse("open_ams_people:member", args=[ada.pk])


def test_an_unknown_person_is_not_found(client):
    login(client, "membership")
    assert client.get(reverse("open_ams_people:member", args=[999999])).status_code == 404


def test_groups_registers_its_panel():
    assert "groups" in [panel.key for panel in member_panels()]


def test_the_registry_refuses_a_second_key_and_a_tab_without_a_label():
    def context(request, person):
        return {}

    with pytest.raises(ValueError, match="twice"):
        register_member_panel(MemberPanel("groups", "Groups", "x.html", context))
    with pytest.raises(ValueError, match="tab_label"):
        register_member_panel(MemberPanel("test_only", "Notes", "x.html", context, tab="notes"))
