# SPDX-License-Identifier: AGPL-3.0-or-later
"""open_ams.groups and federation: groups, terms, code lists, catalogue, field policy, scopes and history (D-0028,
D-0029, D-0134). Names are invented."""

import datetime
import uuid

import pytest
from django.contrib.auth.models import Group as Role
from django.core.exceptions import ImproperlyConfigured, ValidationError
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.test import override_settings

from open_ams import history, permissions, reporting
from open_ams.accounts.models import User
from open_ams.groups.models import Group, GroupMembership, GroupType, Position
from open_ams.people.federation import federation, this_association
from open_ams.people.models import Organization, Person
from open_ams.permissions import SYNC_SUBJECT, Access, member, staff
from open_ams.reporting.checks import check_field, problems

pytestmark = pytest.mark.django_db

D = datetime.date


def violates(callable_) -> bool:
    try:
        with transaction.atomic():
            callable_()
    except IntegrityError:
        return True
    return False


def group_type(code: str = "committee") -> GroupType:
    return GroupType.objects.get(code=code)


def position(code: str = "member") -> Position:
    return Position.objects.get(code=code)


@pytest.fixture
def ada() -> Person:
    return Person.objects.create(given_name="Ada", family_name="Quill")


@pytest.fixture
def board() -> Group:
    return Group.objects.create(name="Board of Directors", type=group_type("board"), visibility="members")


def term(group, person, code="member", start=None, end=None) -> GroupMembership:
    return GroupMembership.objects.create(
        group=group, person=person, position=position(code), start_date=start, end_date=end
    )


# --- records and constraints ---


def test_the_starter_code_lists_are_installed():
    assert set(GroupType.objects.values_list("code", flat=True)) >= {"board", "committee", "chapter", "task_force"}
    assert set(Position.objects.values_list("code", flat=True)) >= {"chair", "vice_chair", "member", "staff_liaison"}


def test_a_group_has_a_name_a_type_and_dates_in_order(board):
    assert board.uuid and str(board) == "Board of Directors"
    assert board.visibility == "members"
    assert Group(name="Quiet", type=group_type()).visibility == Group.Visibility.STAFF  # hidden unless chosen
    assert violates(lambda: Group.objects.create(name="", type=group_type()))
    assert violates(
        lambda: Group.objects.create(name="Late", type=group_type(), start_date=D(2026, 2, 1), end_date=D(2026, 1, 1))
    )
    with pytest.raises(ValidationError, match="end date is before"):
        Group(name="Late", type=group_type(), start_date=D(2026, 2, 1), end_date=D(2026, 1, 1)).full_clean()


def test_a_group_type_or_position_in_use_cannot_be_deleted(board, ada):
    term(board, ada)
    with pytest.raises(ProtectedError):
        group_type("board").delete()
    with pytest.raises(ProtectedError):
        position("member").delete()


def test_a_group_cannot_be_its_own_ancestor(board):
    finance = Group.objects.create(name="Finance", type=group_type(), parent=board)
    board.parent = finance
    with pytest.raises(ValidationError, match="own parent"):
        board.full_clean()
    finance.parent = finance
    with pytest.raises(ValidationError, match="own parent"):
        finance.full_clean()
    assert list(board.children.all()) == [finance]


def test_past_terms_stay_and_a_person_may_hold_several_positions(board, ada):
    term(board, ada, "member", D(2024, 1, 1), D(2024, 12, 31))
    term(board, ada, "member", D(2025, 1, 1), D(2025, 12, 31))  # back-to-back terms are fine
    term(board, ada, "chair", D(2025, 1, 1))
    assert ada.group_memberships.count() == 3


def test_the_same_position_cannot_overlap_in_the_same_group(board, ada):
    term(board, ada, "chair", D(2025, 1, 1), D(2025, 12, 31))
    assert violates(lambda: term(board, ada, "chair", D(2025, 12, 31)))  # one shared day
    assert violates(lambda: term(board, ada, "chair"))  # an open term covers all time
    overlapping = GroupMembership(group=board, person=ada, position=position("chair"), start_date=D(2025, 6, 1))
    with pytest.raises(ValidationError, match="already holds this position"):
        overlapping.full_clean()
    other = Group.objects.create(name="Finance", type=group_type())
    term(other, ada, "chair", D(2025, 1, 1))  # another group is fine


def test_a_term_with_dates_out_of_order_is_refused(board, ada):
    assert violates(lambda: term(board, ada, start=D(2025, 2, 1), end=D(2025, 1, 1)))
    with pytest.raises(ValidationError, match="end date is before"):
        GroupMembership(
            group=board, person=ada, position=position(), start_date=D(2025, 2, 1), end_date=D(2025, 1, 1)
        ).full_clean()


def test_current_terms_and_groups(board, ada):
    ben = Person.objects.create(given_name="Ben", family_name="Stroud")
    term(board, ada, start=D(2025, 1, 1), end=D(2025, 12, 31))
    term(board, ben, start=D(2026, 1, 1))
    assert [t.person for t in GroupMembership.objects.current(D(2025, 6, 1))] == [ada]
    assert [t.person for t in GroupMembership.objects.current(D(2026, 6, 1))] == [ben]
    Group.objects.create(name="Old task force", type=group_type("task_force"), end_date=D(2020, 1, 1))
    assert list(Group.objects.current(D(2026, 6, 1))) == [board]


def test_deleting_a_person_or_group_deletes_their_terms(board, ada):
    term(board, ada)
    ada.delete()
    assert GroupMembership.objects.count() == 0


def test_changes_are_recorded_in_the_history(board, ada):
    membership = term(board, ada)
    membership.end_date = D(2026, 12, 31)
    membership.save()
    assert [e.pgh_label for e in history.events_for(membership)] == ["update", "insert"]  # newest first


# --- federation (D-0029) ---


def test_an_associations_parent_is_an_association():
    national = Organization.objects.create(name="National Association", kind="association")
    company = Organization.objects.create(name="Harbour Realty", kind="company")
    local = Organization(name="Local Association", kind="association", parent=company)
    with pytest.raises(ValidationError, match="must be an association"):
        local.full_clean()
    local.parent = national
    local.full_clean()


def test_this_association_comes_from_the_setting():
    national = Organization.objects.create(name="National Association", kind="association")
    state = Organization.objects.create(name="State Association", kind="association", parent=national)
    local = Organization.objects.create(name="Local Association", kind="association", parent=state)
    office = Organization.objects.create(name="Harbour Realty", kind="office")
    with override_settings(ASSOCIATION_UUID=None):
        assert this_association() is None
    with override_settings(ASSOCIATION_UUID=local.uuid):
        assert this_association() == local
        assert federation(this_association()) == [local, state, national]
    with (
        override_settings(ASSOCIATION_UUID=office.uuid),
        pytest.raises(ImproperlyConfigured, match="not an association"),
    ):
        this_association()
    with override_settings(ASSOCIATION_UUID=uuid.uuid4()), pytest.raises(ImproperlyConfigured, match="names no"):
        this_association()


# --- catalogue ---


def test_the_groups_catalogue_passes_its_checks():
    assert problems(reporting.catalogue) == []
    from open_ams.permissions.checks import problems as permission_problems

    assert permission_problems(permissions.service) == []


def every_path():
    from open_ams.reporting import catalogue

    return [(key, path) for key in ("groups", "group_memberships") for path in catalogue.paths(key, depth=1)]


@pytest.mark.parametrize(("source", "path"), every_path())
def test_every_groups_field_filters_groups_sums_and_exports(source, path, board, ada):
    term(board, ada, "chair", D(2025, 1, 1))
    check_field(reporting.catalogue, source, path)


def test_people_reach_their_group_terms_through_the_catalogue(board, ada):
    term(board, ada, "chair")
    check_field(reporting.catalogue, "people", "group_memberships.position")
    resolved = reporting.resolve("people", "group_memberships.group.name")
    assert set(Person.objects.annotate(g=resolved.expression()).values_list("g", flat=True)) == {"Board of Directors"}


# --- field policy and scopes ---


def make_user(name: str, *roles: str) -> User:
    user = User.objects.create_user(f"{name}@example.org", password="a long passphrase here")
    for role in roles:
        user.groups.add(Role.objects.get(role__starter=role))
    return User.objects.get(pk=user.pk)


def test_starter_roles_hold_the_groups_permissions():
    membership = set(Role.objects.get(role__starter="membership").permissions.values_list("codename", flat=True))
    assert {"view_group", "add_groupmembership", "change_position"} <= membership
    assert "delete_grouptype" not in membership
    read_only = set(Role.objects.get(role__starter="read_only").permissions.values_list("codename", flat=True))
    assert "view_groupmembership" in read_only and "change_group" not in read_only


def test_staff_and_members_see_group_fields_by_the_rules():
    clerk = staff(make_user("clerk", "membership"))
    you = member(make_user("you"))
    assert permissions.field_access(clerk, "groups", "name") is Access.EDIT
    assert permissions.field_access(clerk, "group_memberships", "position") is Access.EDIT
    assert permissions.field_access(you, "groups", "name") is Access.VIEW
    assert permissions.field_access(you, "group_memberships", "start_date") is Access.VIEW
    assert permissions.field_access(you, "groups", "visibility") is Access.NONE


def test_members_see_visible_groups_their_own_groups_and_only_their_own_terms(board, ada):
    you = make_user("you")
    ada.account = you
    ada.save()
    ben = Person.objects.create(given_name="Ben", family_name="Stroud")
    hidden = Group.objects.create(name="Grievance panel", type=group_type())
    mine = Group.objects.create(name="Awards", type=group_type())  # staff-only, but Ada serves on it
    public = Group.objects.create(name="Young Professionals", type=group_type("interest_group"), visibility="public")
    term(mine, ada)
    term(board, ben, "chair")
    term(hidden, ben)
    subject = member(you)
    assert set(permissions.scoped(subject, "groups")) == {board, mine, public}
    assert [t.group for t in permissions.scoped(subject, "group_memberships")] == [mine]
    assert permissions.scoped(member(None), "groups").count() == 0
    assert permissions.scoped(member(None), "group_memberships").count() == 0
    assert permissions.scoped(SYNC_SUBJECT, "group_memberships").count() == 3
    assert permissions.scoped(staff(make_user("clerk", "membership")), "groups").count() == 4
