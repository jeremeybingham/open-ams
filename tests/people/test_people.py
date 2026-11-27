# SPDX-License-Identifier: AGPL-3.0-or-later
"""open_ams.people: records, constraints, code lists, catalogue, field policy, scopes and history (D-0021, D-0027,
D-0033, D-0101, D-0106). Names and addresses are invented."""

import datetime

import pytest
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from open_ams import history, permissions, reporting
from open_ams.accounts.models import User
from open_ams.core.models import SensitiveField
from open_ams.people.models import (
    Address,
    ContactType,
    EmailAddress,
    Organization,
    Person,
    Phone,
    Relationship,
    RelationshipRole,
)
from open_ams.permissions import SYNC_SUBJECT, Access, Subject, member, staff
from open_ams.reporting.checks import check_field, problems

pytestmark = pytest.mark.django_db


def contact_type(kind: str, code: str = "home") -> ContactType:
    return ContactType.objects.get(kind=kind, code=code)


def role(code: str = "employee") -> RelationshipRole:
    return RelationshipRole.objects.get(code=code)


def violates(callable_) -> bool:
    try:
        with transaction.atomic():
            callable_()
    except IntegrityError:
        return True
    return False


@pytest.fixture
def ada() -> Person:
    return Person.objects.create(given_name="Ada", family_name="Quill", member_number="1001")


@pytest.fixture
def office() -> Organization:
    return Organization.objects.create(name="Harbour Realty", kind=Organization.Kind.OFFICE)


# --- records and constraints ---


def test_the_starter_code_lists_are_installed():
    assert set(RelationshipRole.objects.values_list("code", flat=True)) >= {"employee", "owner", "office_manager"}
    assert ContactType.objects.filter(kind="email", code="home").exists()
    assert ContactType.objects.filter(kind="phone", code="mobile").exists()
    assert ContactType.objects.filter(kind="address", code="mailing").exists()


def test_a_person_has_a_uuid_a_name_and_an_optional_unique_member_number(ada):
    assert ada.uuid and str(ada) == "Ada Quill"
    ada.preferred_name = "Addie"
    assert ada.display_name == "Addie Quill"
    assert violates(lambda: Person.objects.create())
    assert violates(lambda: Person.objects.create(family_name="Other", member_number="1001"))
    assert violates(lambda: Person.objects.create(family_name="Other", member_number=""))
    blank = Person(family_name="Lone", member_number="")
    blank.full_clean()
    assert blank.member_number is None
    with pytest.raises(ValidationError, match="given name or a family name"):
        Person().full_clean()
    Person.objects.create(family_name="One")
    Person.objects.create(family_name="Two")  # many people with no member number


def test_names_have_no_length_limit():
    long = "N" * 500
    person = Person.objects.create(given_name=long, family_name=long)
    person.full_clean()


def test_an_organization_cannot_be_its_own_ancestor(office):
    branch = Organization.objects.create(name="Harbour Realty North", kind="office", parent=office)
    office.parent = branch
    with pytest.raises(ValidationError, match="its own parent"):
        office.full_clean()
    assert violates(lambda: Organization.objects.filter(pk=office.pk).update(parent=office))


def test_a_person_has_one_current_primary_relationship(ada, office):
    other = Organization.objects.create(name="Bay Homes", kind="office")
    Relationship.objects.create(person=ada, organization=office, role=role(), is_primary=True)
    assert violates(lambda: Relationship.objects.create(person=ada, organization=other, role=role(), is_primary=True))
    # Past primaries stay as history.
    Relationship.objects.filter(person=ada).update(end_date=datetime.date(2026, 1, 31))
    Relationship.objects.create(person=ada, organization=other, role=role(), is_primary=True)
    assert violates(
        lambda: Relationship.objects.create(
            person=ada,
            organization=other,
            role=role(),
            start_date=datetime.date(2026, 2, 1),
            end_date=datetime.date(2026, 1, 1),
        )
    )


def test_a_contact_point_has_exactly_one_owner(ada, office):
    kind = contact_type("email")
    assert violates(lambda: EmailAddress.objects.create(email="a@example.org", type=kind))
    assert violates(
        lambda: EmailAddress.objects.create(email="a@example.org", type=kind, person=ada, organization=office)
    )
    EmailAddress.objects.create(email="info@example.org", type=contact_type("email", "business"), organization=office)
    assert [e.email for e in office.email_addresses.all()] == ["info@example.org"]
    with pytest.raises(ValidationError, match="not both"):
        EmailAddress(email="a@example.org", type=kind).full_clean()


def test_one_preferred_contact_point_per_owner_and_type(ada):
    home = contact_type("phone", "home")
    Phone.objects.create(person=ada, type=home, number="+353 1 555 0100", is_preferred=True)
    assert violates(lambda: Phone.objects.create(person=ada, type=home, number="+353 1 555 0101", is_preferred=True))
    Phone.objects.create(person=ada, type=home, number="+353 1 555 0101")
    Phone.objects.create(person=ada, type=contact_type("phone", "mobile"), number="+353 85 555 0102", is_preferred=True)
    assert ada.phones.count() == 3


def test_a_contact_point_uses_a_type_of_its_own_kind(ada):
    with pytest.raises(ValidationError, match="not for this kind"):
        Address(person=ada, type=contact_type("email"), line1="1 Main Street").full_clean()
    Address(person=ada, type=contact_type("address"), line1="1 Main Street", country="IE").full_clean()


def test_changes_are_recorded_in_the_history(ada):
    ada.family_name = "Quillon"
    ada.save()
    events = list(history.events_for(ada))
    assert [e.pgh_label for e in events] == ["update", "insert"]
    assert events[0].pgh_diff["family_name"] == ["Quill", "Quillon"]


# --- catalogue ---


def test_the_people_catalogue_passes_its_checks():
    assert problems(reporting.catalogue) == []
    assert permissions.service.catalogue is reporting.catalogue
    from open_ams.permissions.checks import problems as permission_problems

    assert permission_problems(permissions.service) == []


PEOPLE_SOURCES = ("people", "organizations", "relationships", "email_addresses", "phones", "addresses")


def every_path():
    from open_ams.reporting import catalogue

    return [(key, path) for key in PEOPLE_SOURCES for path in catalogue.paths(key, depth=1)]


@pytest.mark.parametrize(("source", "path"), every_path())
def test_every_people_field_filters_groups_sums_and_exports(source, path, ada, office):
    Relationship.objects.create(person=ada, organization=office, role=role(), is_primary=True)
    EmailAddress.objects.create(person=ada, type=contact_type("email"), email="ada@example.org")
    Phone.objects.create(organization=office, type=contact_type("phone", "business"), number="555 0100")
    Address.objects.create(person=ada, type=contact_type("address"), line1="1 Main Street", country="IE")
    check_field(reporting.catalogue, source, path)


def test_the_name_field_works_through_a_relation(ada, office):
    Relationship.objects.create(person=ada, organization=office, role=role())
    resolved = reporting.resolve("relationships", "person.name")
    names = set(Relationship.objects.annotate(n=resolved.expression()).values_list("n", flat=True))
    assert names == {"Ada Quill"}


# --- field policy and scopes ---


def make_user(name: str, *groups: str, **extra) -> User:
    user = User.objects.create_user(f"{name}@example.org", password="a long passphrase here", **extra)
    for group in groups:
        user.groups.add(Group.objects.get(role__starter=group))
    return User.objects.get(pk=user.pk)


def test_starter_roles_hold_the_people_permissions():
    membership = Group.objects.get(role__starter="membership")
    read_only = Group.objects.get(role__starter="read_only")
    names = set(membership.permissions.values_list("codename", flat=True))
    assert {"view_person", "change_person", "add_emailaddress", "change_relationshiprole"} <= names
    read_names = set(read_only.permissions.values_list("codename", flat=True))
    assert "view_person" in read_names and "change_person" not in read_names
    assert Group.objects.get(role__starter="executive").permissions.filter(codename="add_sensitivefield").exists()


def test_staff_see_and_edit_people_fields_through_their_roles():
    clerk = staff(make_user("clerk", "membership"))
    reader = staff(make_user("reader", "read_only"))
    nobody = staff(make_user("nobody"))
    assert permissions.field_access(clerk, "people", "family_name") is Access.EDIT
    assert permissions.field_access(reader, "people", "family_name") is Access.VIEW
    assert permissions.field_access(nobody, "people", "family_name") is Access.NONE
    assert permissions.field_access(clerk, "people", "email_addresses.email") is Access.VIEW  # edited on its own row
    assert permissions.field_access(clerk, "email_addresses", "email") is Access.EDIT


def test_members_see_their_record_and_edit_only_what_the_rules_allow():
    you = member(make_user("you"))
    assert permissions.field_access(you, "people", "family_name") is Access.VIEW
    assert permissions.field_access(you, "people", "preferred_name") is Access.EDIT
    assert permissions.field_access(you, "email_addresses", "email") is Access.EDIT
    assert permissions.field_access(you, "people", "created_at") is Access.NONE
    assert permissions.field_access(SYNC_SUBJECT, "people", "member_number") is Access.EDIT


def test_birth_date_is_hidden_until_the_association_turns_it_on():
    executive = staff(make_user("exec", "executive"))
    clerk = staff(make_user("clerk", "membership"))
    you = member(make_user("you"))
    for subject in (executive, clerk, you):
        assert permissions.field_access(subject, "people", "birth_date") is Access.NONE
    SensitiveField.objects.create(source="people", field="birth_date")
    assert permissions.field_access(executive, "people", "birth_date") is Access.EDIT
    assert permissions.field_access(clerk, "people", "birth_date") is Access.NONE  # no sensitive-data permission
    assert permissions.field_access(you, "people", "birth_date") is Access.EDIT  # their own
    assert permissions.field_access(executive, "relationships", "person.birth_date") is Access.VIEW


def test_members_see_only_their_own_rows(ada, office):
    you = make_user("you")
    ada.account = you
    ada.save()
    other = Person.objects.create(given_name="Ben", family_name="Stroud")
    elsewhere = Organization.objects.create(name="Bay Homes", kind="office")
    Relationship.objects.create(person=ada, organization=office, role=role())
    Relationship.objects.create(person=other, organization=elsewhere, role=role())
    EmailAddress.objects.create(person=ada, type=contact_type("email"), email="ada@example.org")
    EmailAddress.objects.create(person=other, type=contact_type("email"), email="ben@example.org")
    EmailAddress.objects.create(organization=office, type=contact_type("email", "business"), email="info@example.org")
    subject = member(you)
    assert list(permissions.scoped(subject, "people")) == [ada]
    assert [r.organization for r in permissions.scoped(subject, "relationships")] == [office]
    assert list(permissions.scoped(subject, "organizations")) == [office]
    assert [e.email for e in permissions.scoped(subject, "email_addresses")] == ["ada@example.org"]
    assert permissions.scoped(subject, "phones").count() == 0
    # Staff see every row; the sync too.
    assert permissions.scoped(staff(make_user("clerk", "membership")), "people").count() == 2
    assert permissions.scoped(SYNC_SUBJECT, "email_addresses").count() == 3


def test_a_member_without_an_account_sees_nothing():
    # Regression guard: "own record" must not match the people who have no login.
    Person.objects.create(given_name="Ben", family_name="Stroud")
    assert permissions.scoped(member(None), "people").count() == 0
    assert permissions.scoped(Subject(permissions.Actor.MEMBER, user=None), "organizations").count() == 0


def test_brokers_get_nothing_from_the_core(ada):
    broker = permissions.broker(make_user("broker"))
    assert permissions.scoped(broker, "people").count() == 0
    assert permissions.field_access(broker, "people", "family_name") is Access.NONE
