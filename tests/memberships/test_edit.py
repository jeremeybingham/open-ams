# SPDX-License-Identifier: AGPL-3.0-or-later
"""The memberships edit service (#182): adding memberships and terms by hand and correcting a term's dates, through
the action permissions, record scopes and field policy, with eligibility warnings staff override with a note. Names
are invented."""

import datetime

import pytest
from django.contrib.auth.models import Group as Role
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import override_settings

from open_ams.accounts.models import User
from open_ams.history import events_for
from open_ams.memberships import edit
from open_ams.memberships.models import EligibilityRule, Membership, MembershipTerm, MembershipType, Status, TermRule
from open_ams.people.edit import FieldNotEditable
from open_ams.people.models import Organization, Person
from open_ams.permissions import api_client, staff

pytestmark = pytest.mark.django_db

D = datetime.date
G = MembershipTerm.Granted
MARCH_5 = D(2026, 3, 5)


def user_with(*roles: str, name: str = "clerk") -> User:
    user = User.objects.create_user(f"{name}@example.org", password="a long passphrase here")
    for role in roles:
        user.groups.add(Role.objects.get(role__starter=role))
    return User.objects.get(pk=user.pk)


WRITE = {
    "people.view_person",
    *(f"memberships.{a}_{m}" for a in ("view", "add", "change") for m in ("membership", "membershipterm")),
}


class _ApiClient:
    def __init__(self, pk: int) -> None:
        self.pk = pk


@pytest.fixture
def here() -> Organization:
    association = Organization.objects.create(name="Riverbend Area Association", kind=Organization.Kind.ASSOCIATION)
    with override_settings(ASSOCIATION_UUID=association.uuid):
        yield association


@pytest.fixture
def clerk():
    return staff(user_with("membership"))


@pytest.fixture
def viewer():
    return staff(user_with("read_only", name="viewer"))


@pytest.fixture
def ada() -> Person:
    return Person.objects.create(given_name="Ada", family_name="Quill", birth_date=D(1990, 5, 20))


@pytest.fixture
def regular() -> MembershipType:
    return MembershipType.objects.create(code="regular", label="Regular")


@pytest.fixture
def associate() -> MembershipType:
    return MembershipType.objects.create(code="associate", label="Associate", term_rule=TermRule.ANNIVERSARY)


# --- adding a membership ---


def test_staff_add_an_active_membership_with_its_first_term(here, clerk, ada, associate):
    membership = edit.create_membership(ada, associate, by=clerk, joined_on=MARCH_5)
    assert membership.status == Status.ACTIVE and membership.association == here
    term = membership.terms.get()
    assert (term.start_date, term.end_date, term.granted) == (MARCH_5, D(2027, 3, 4), G.JOIN)
    assert [e.pgh_label for e in events_for(membership)] == ["insert"]


def test_a_membership_added_as_applied_has_no_term(here, clerk, ada, regular):
    membership = edit.create_membership(ada, regular, by=clerk, joined_on=MARCH_5, status=Status.APPLIED)
    assert membership.status == Status.APPLIED and not membership.terms.exists()


def test_only_starting_statuses_are_allowed(here, clerk, ada, regular):
    for status in (Status.SUSPENDED, Status.TERMINATED, Status.LAPSED):
        with pytest.raises(ValidationError):
            edit.create_membership(ada, regular, by=clerk, joined_on=MARCH_5, status=status)
    assert not Membership.objects.exists()


def test_a_held_membership_is_not_added_twice(here, clerk, ada, regular):
    edit.create_membership(ada, regular, by=clerk, joined_on=MARCH_5)
    with pytest.raises(ValidationError):
        edit.create_membership(ada, regular, by=clerk, joined_on=D(2026, 4, 1))


def test_a_failed_check_needs_a_note_to_go_ahead(here, clerk, ada, regular):
    EligibilityRule.objects.create(membership_type=regular, check_key="minimum_age", number=60)
    with pytest.raises(edit.NotEligible) as failed:
        edit.create_membership(ada, regular, by=clerk, joined_on=MARCH_5)
    assert failed.value.reasons and not Membership.objects.exists()
    membership = edit.create_membership(ada, regular, by=clerk, joined_on=MARCH_5, note="  Board approved.  ")
    assert membership.terms.get().note == "Board approved."


def test_an_organization_holds_a_membership_its_type_allows(here, clerk, regular):
    firm = Organization.objects.create(name="Larkspur Realty", kind=Organization.Kind.COMPANY)
    regular.holder_kind = "organization"
    regular.save()
    membership = edit.create_membership(firm, regular, by=clerk, joined_on=MARCH_5)
    assert membership.organization == firm and membership.terms.count() == 1


def test_read_only_staff_cannot_add(here, viewer, ada, regular):
    with pytest.raises(PermissionDenied):
        edit.create_membership(ada, regular, by=viewer, joined_on=MARCH_5)


def test_an_api_client_adds_a_membership_with_history(here, ada, regular):
    client = api_client(
        _ApiClient(9),
        permissions=WRITE,
    )
    membership = edit.create_membership(ada, regular, by=client, joined_on=MARCH_5)
    assert next(iter(events_for(membership))).pgh_context["api_client"] == 9


# --- terms ---


def test_staff_add_the_next_term_as_a_renewal(here, clerk, ada, associate):
    membership = edit.create_membership(ada, associate, by=clerk, joined_on=MARCH_5)
    term = edit.add_term(membership, by=clerk)
    assert (term.start_date, term.end_date, term.granted) == (D(2027, 3, 5), D(2028, 3, 4), G.RENEWAL)


def test_a_term_entered_by_staff_skips_the_checks(here, clerk, ada, regular):
    membership = edit.create_membership(ada, regular, by=clerk, joined_on=MARCH_5)
    EligibilityRule.objects.create(membership_type=regular, check_key="minimum_age", number=60)
    with pytest.raises(edit.NotEligible):
        edit.add_term(membership, by=clerk)
    term = edit.add_term(membership, by=clerk, granted=G.STAFF, end=D(2027, 6, 30))
    assert term.end_date == D(2027, 6, 30)


def test_no_term_for_an_application_or_an_imported_grant(here, clerk, ada, regular):
    membership = edit.create_membership(ada, regular, by=clerk, joined_on=MARCH_5, status=Status.APPLIED)
    with pytest.raises(ValidationError):
        edit.add_term(membership, by=clerk)
    held = edit.create_membership(ada, MembershipType.objects.create(code="x", label="X"), by=clerk, joined_on=MARCH_5)
    with pytest.raises(ValidationError):
        edit.add_term(held, by=clerk, granted=G.IMPORT)


def test_overlapping_terms_are_refused(here, clerk, ada, regular):
    membership = edit.create_membership(ada, regular, by=clerk, joined_on=MARCH_5)
    with pytest.raises(ValidationError):
        edit.add_term(membership, by=clerk, granted=G.STAFF, start=D(2026, 6, 1))


def test_staff_correct_a_terms_dates(here, clerk, viewer, ada, regular):
    membership = edit.create_membership(ada, regular, by=clerk, joined_on=MARCH_5)
    term = membership.terms.get()
    edit.change_term(term, by=clerk, end_date=D(2026, 12, 31), note="Typo on the form.")
    term.refresh_from_db()
    assert (term.end_date, term.note) == (D(2026, 12, 31), "Typo on the form.")
    with pytest.raises(ValidationError):
        edit.change_term(term, by=clerk, end_date=D(2026, 1, 1))  # before it starts
    with pytest.raises(PermissionDenied):
        edit.change_term(term, by=viewer, end_date=D(2026, 11, 30))
    assert edit.in_use(term) == []


def test_an_api_client_without_term_access_cannot_add_one(here, ada, regular):
    client = api_client(_ApiClient(3), permissions=WRITE - {"memberships.add_membershipterm"})
    with pytest.raises(PermissionDenied):
        edit.create_membership(ada, regular, by=client, joined_on=MARCH_5)
    assert edit.create_membership(ada, regular, by=client, joined_on=MARCH_5, first_term=False).pk


def test_field_rules_refuse_what_a_subject_may_not_edit(here, ada, regular, monkeypatch):
    client = api_client(_ApiClient(4), permissions=WRITE)
    monkeypatch.setattr(edit, "can_edit", lambda by, source, name: name != "joined_on")
    with pytest.raises(FieldNotEditable):
        edit.create_membership(ada, regular, by=client, joined_on=MARCH_5, first_term=False)
