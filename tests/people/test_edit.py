# SPDX-License-Identifier: AGPL-3.0-or-later
"""The people edit service (#181): adding and changing people, organizations, contact points and relationships
through the action permissions, record scopes and field policy, with history and duplicate flags. Names and
addresses are invented."""

import datetime

import pytest
from django.contrib.auth.models import Group as Role
from django.core.exceptions import PermissionDenied, ValidationError

from open_ams import history
from open_ams.accounts.models import User
from open_ams.core.models import CustomFieldDefinition
from open_ams.history import events_for
from open_ams.people import edit
from open_ams.people.models import (
    DuplicatePair,
    EmailAddress,
    Organization,
    Person,
    Phone,
    Relationship,
    RelationshipRole,
)
from open_ams.permissions import api_client, member, staff

pytestmark = pytest.mark.django_db


def user_with(*roles: str, name: str = "clerk") -> User:
    user = User.objects.create_user(f"{name}@example.org", password="a long passphrase here")
    for role in roles:
        user.groups.add(Role.objects.get(role__starter=role))
    return User.objects.get(pk=user.pk)


@pytest.fixture
def clerk():
    return staff(user_with("membership"))


@pytest.fixture
def viewer():
    return staff(user_with("read_only", name="viewer"))


@pytest.fixture
def ada() -> Person:
    return Person.objects.create(given_name="Ada", family_name="Quill")


def test_staff_add_a_person_with_history(clerk):
    with history.context(user=clerk.user.pk):
        person = edit.create_person(by=clerk, values={"given_name": "Cora", "family_name": "Vance", "prefix": None})
    assert person.pk and person.prefix == ""
    events = list(events_for(person))
    assert [e.pgh_label for e in events] == ["insert"]
    assert events[0].pgh_context["user"] == clerk.user.pk


def test_a_read_only_role_may_not_add_or_change(viewer, ada):
    with pytest.raises(PermissionDenied):
        edit.create_person(by=viewer, values={"given_name": "Cora", "family_name": "Vance"})
    with pytest.raises(PermissionDenied):
        edit.update_person(ada, by=viewer, values={"given_name": "Ida"})
    assert Person.objects.get(pk=ada.pk).given_name == "Ada"


def test_unknown_fields_are_refused(clerk, ada):
    with pytest.raises(ValidationError) as caught:
        edit.update_person(ada, by=clerk, values={"account": 1})
    assert "account" in caught.value.message_dict


def test_model_checks_run(clerk, ada):
    with pytest.raises(ValidationError) as caught:
        edit.update_person(ada, by=clerk, values={"given_name": "", "family_name": None})
    assert caught.value.messages  # a person needs a name (a model constraint)


def test_a_possible_duplicate_is_flagged_never_refused(clerk, ada):
    person = edit.create_person(by=clerk, values={"given_name": "Ada", "family_name": "Quill"})
    pair = DuplicatePair.objects.get()
    assert {pair.person_a_id, pair.person_b_id} == {ada.pk, person.pk}


def test_a_new_email_address_is_checked_for_duplicates(clerk, ada):
    EmailAddress.objects.create(person=ada, email="shared@example.org", type=_type("email", "home"))
    other = edit.create_person(by=clerk, values={"given_name": "Zed", "family_name": "Ostrander"})
    assert not DuplicatePair.objects.exists()
    edit.add_contact(other, EmailAddress, by=clerk, values={"email": "Shared@example.org", "type": "home"})
    assert DuplicatePair.objects.filter(same_email=True).exists()


def _type(kind: str, code: str):
    from open_ams.people.models import ContactType

    return ContactType.objects.get(kind=kind, code=code)


def test_custom_fields_are_set_cleared_and_checked(clerk, ada):
    CustomFieldDefinition.objects.create(
        record_kind=_content_type(Person), key="shirt", label="Shirt size", type=CustomFieldDefinition.Type.TEXT
    )
    edit.update_person(ada, by=clerk, values={}, custom={"shirt": "M"})
    assert Person.objects.get(pk=ada.pk).custom == {"shirt": "M"}
    edit.update_person(ada, by=clerk, values={}, custom={"shirt": None})
    assert Person.objects.get(pk=ada.pk).custom == {}
    with pytest.raises(ValidationError):
        edit.update_person(ada, by=clerk, values={}, custom={"no_such_key": "x"})


def _content_type(model):
    from django.contrib.contenttypes.models import ContentType

    return ContentType.objects.get_for_model(model)


def test_a_new_preferred_contact_point_takes_over(clerk, ada):
    first = edit.add_contact(
        ada, Phone, by=clerk, values={"number": "555-0100", "type": "mobile", "is_preferred": True}
    )
    second = edit.add_contact(
        ada, Phone, by=clerk, values={"number": "555-0101", "type": "mobile", "is_preferred": True}
    )
    first.refresh_from_db()
    assert second.is_preferred and not first.is_preferred
    edit.update_contact(first, by=clerk, values={"is_preferred": True})
    second.refresh_from_db()
    assert not second.is_preferred


def test_contact_types_are_checked(clerk, ada):
    with pytest.raises(ValidationError):
        edit.add_contact(ada, Phone, by=clerk, values={"number": "555-0100", "type": "no_such_type"})
    with pytest.raises(ValidationError):  # an address type, not a phone type
        edit.add_contact(ada, Phone, by=clerk, values={"number": "555-0100", "type": "mailing"})


def test_remove_a_contact_point(clerk, viewer, ada):
    row = edit.add_contact(ada, EmailAddress, by=clerk, values={"email": "ada@example.org", "type": "home"})
    with pytest.raises(PermissionDenied):
        edit.remove_contact(row, by=viewer)
    edit.remove_contact(row, by=clerk)
    assert not EmailAddress.objects.exists()


def test_a_member_changes_only_their_own_record(ada):
    user = user_with(name="ada")
    ada.account = user
    ada.save()
    other = Person.objects.create(given_name="Bram", family_name="Okafor")
    me = member(user)
    edit.update_person(ada, by=me, values={"preferred_name": "Addie"})
    assert Person.objects.get(pk=ada.pk).preferred_name == "Addie"
    with pytest.raises(PermissionDenied):
        edit.update_person(other, by=me, values={"preferred_name": "B"})
    with pytest.raises(edit.FieldNotEditable) as caught:
        edit.update_person(ada, by=me, values={"member_number": "1"})
    assert caught.value.fields == ["member_number"]
    with pytest.raises(PermissionDenied):
        edit.create_person(by=me, values={"given_name": "New", "family_name": "Person"})
    row = edit.add_contact(ada, EmailAddress, by=me, values={"email": "ada@example.org", "type": "home"})
    assert row.person_id == ada.pk


def test_a_member_may_not_add_contact_points_to_their_organization(ada):
    user = user_with(name="ada")
    ada.account = user
    ada.save()
    office = Organization.objects.create(name="Quill Realty")
    Relationship.objects.create(person=ada, organization=office, role=RelationshipRole.objects.get(code="employee"))
    with pytest.raises(PermissionDenied):
        edit.add_contact(office, EmailAddress, by=member(user), values={"email": "x@example.org", "type": "business"})


def test_organizations_and_their_parent(clerk, viewer):
    firm = edit.create_organization(by=clerk, values={"name": "Quill Realty", "kind": "company"})
    branch = edit.create_organization(by=clerk, values={"name": "Quill Realty North", "kind": "office", "parent": firm})
    assert branch.parent == firm
    edit.update_organization(branch, by=clerk, values={"parent": None})
    assert Organization.objects.get(pk=branch.pk).parent is None
    with pytest.raises(PermissionDenied):
        edit.update_organization(branch, by=viewer, values={"name": "X"})


def test_relationships_start_and_end(clerk, viewer, ada):
    office = Organization.objects.create(name="Quill Realty")
    other = Organization.objects.create(name="Vance Homes")
    employee = RelationshipRole.objects.get(code="employee")
    start = datetime.date(2025, 1, 1)
    first = edit.add_relationship(ada, office, by=clerk, role=employee, start_date=start, is_primary=True)
    second = edit.add_relationship(ada, other, by=clerk, role=employee, is_primary=True)
    first.refresh_from_db()
    assert second.is_primary and not first.is_primary
    with pytest.raises(PermissionDenied):
        edit.end_relationship(first, by=viewer, end_date=datetime.date(2026, 1, 1))
    with pytest.raises(ValidationError):  # before it started
        edit.end_relationship(first, by=clerk, end_date=datetime.date(2000, 1, 1))
    edit.end_relationship(first, by=clerk, end_date=datetime.date(2026, 1, 1))
    assert Relationship.objects.get(pk=first.pk).end_date == datetime.date(2026, 1, 1)


def test_an_api_client_writes_only_fields_open_to_tokens(ada):
    client = api_client(
        _ApiClient(7), permissions={"people.change_person", "people.view_person", "people.add_emailaddress"}
    )
    edit.update_person(ada, by=client, values={"preferred_name": "Addie"})
    with pytest.raises(edit.FieldNotEditable):
        edit.update_person(ada, by=client, values={"birth_date": datetime.date(1990, 1, 1)})  # sensitive
    events = list(events_for(Person.objects.get(pk=ada.pk)))
    assert events[0].pgh_context["api_client"] == 7


class _ApiClient:
    def __init__(self, pk: int) -> None:
        self.pk = pk
