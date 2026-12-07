# SPDX-License-Identifier: AGPL-3.0-or-later
"""Adding and changing groups and terms through ``open_ams.groups.edit`` (#186): permissions, scopes, the field
policy and the model's own checks. Names are invented."""

import datetime

import pytest
from django.core.exceptions import PermissionDenied, ValidationError

from open_ams.groups import edit
from open_ams.groups.models import Group, GroupMembership, GroupType, Position
from open_ams.history import events_for
from open_ams.people.models import Person
from open_ams.permissions import api_client, staff
from tests.memberships.test_memberships import make_user

pytestmark = pytest.mark.django_db

D = datetime.date


@pytest.fixture
def clerk():
    return staff(make_user("clerk", "membership"))


@pytest.fixture
def viewer():
    return staff(make_user("viewer", "read_only"))


@pytest.fixture
def board(clerk) -> Group:
    return edit.create_group(by=clerk, values={"name": "Board", "type": GroupType.objects.get(code="board")})


@pytest.fixture
def ada() -> Person:
    return Person.objects.create(given_name="Ada", family_name="Quill")


def position(code: str = "member") -> Position:
    return Position.objects.get(code=code)


def test_create_and_change_a_group(clerk):
    committee = GroupType.objects.get(code="committee")
    group = edit.create_group(by=clerk, values={"name": "Awards", "type": committee, "start_date": D(2026, 1, 1)})
    assert (group.name, group.type, group.visibility) == ("Awards", committee, Group.Visibility.STAFF)
    edit.change_group(group, by=clerk, values={"end_date": D(2026, 6, 30), "description": "Dissolved."})
    group.refresh_from_db()
    assert (group.end_date, group.description) == (D(2026, 6, 30), "Dissolved.")


def test_a_group_cannot_be_its_own_ancestor(clerk, board):
    child = edit.create_group(by=clerk, values={"name": "Audit", "type": board.type, "parent": board})
    with pytest.raises(ValidationError):
        edit.change_group(board, by=clerk, values={"parent": child})
    with pytest.raises(ValidationError):
        edit.change_group(board, by=clerk, values={"end_date": D(2020, 1, 1), "start_date": D(2021, 1, 1)})


def test_a_viewer_may_not_write(viewer, clerk, board, ada):
    with pytest.raises(PermissionDenied):
        edit.create_group(by=viewer, values={"name": "X", "type": board.type})
    with pytest.raises(PermissionDenied):
        edit.change_group(board, by=viewer, values={"name": "Y"})
    with pytest.raises(PermissionDenied):
        edit.add_member(board, ada, position(), by=viewer)
    term = edit.add_member(board, ada, position(), by=clerk)
    with pytest.raises(PermissionDenied):
        edit.end_term(term, by=viewer)


def test_unknown_fields_are_refused(clerk, board):
    with pytest.raises(ValidationError):
        edit.change_group(board, by=clerk, values={"pk": 5})


def test_add_a_person_gives_a_term_from_today(clerk, board, ada):
    term = edit.add_member(board, ada, position("chair"), by=clerk)
    assert (term.start_date, term.end_date) == (edit.today(), None)
    assert list(edit.roster(clerk, board)) == [term]
    # A second position at once is fine; the same one twice over is not.
    edit.add_member(board, ada, position("member"), by=clerk)
    with pytest.raises(ValidationError):
        edit.add_member(board, ada, position("chair"), by=clerk)
    assert GroupMembership.objects.count() == 2


def test_a_retired_position_takes_no_new_terms(clerk, board, ada):
    retired = Position.objects.create(code="old-seat", label="Old seat", active=False)
    with pytest.raises(ValidationError):
        edit.add_member(board, ada, retired, by=clerk)


def test_the_roster_on_a_date(clerk, board, ada):
    edit.add_member(board, ada, position("chair"), by=clerk, start_date=D(2025, 1, 1), end_date=D(2025, 12, 31))
    edit.add_member(board, ada, position("chair"), by=clerk, start_date=D(2026, 1, 1))
    assert [t.start_date for t in edit.roster(clerk, board, D(2025, 6, 1))] == [D(2025, 1, 1)]
    assert [t.start_date for t in edit.roster(clerk, board, D(2026, 6, 1))] == [D(2026, 1, 1)]


def test_end_a_term_keeps_the_others_and_the_history(clerk, board, ada):
    chair = edit.add_member(board, ada, position("chair"), by=clerk, start_date=D(2026, 1, 1))
    edit.add_member(board, ada, position("member"), by=clerk, start_date=D(2026, 1, 1))
    edit.end_term(chair, by=clerk, on=D(2026, 3, 31))
    chair.refresh_from_db()
    assert chair.end_date == D(2026, 3, 31)
    assert [t.position.code for t in edit.roster(clerk, board, D(2026, 6, 1))] == ["member"]
    assert GroupMembership.objects.count() == 2
    with pytest.raises(ValidationError):  # before its start
        edit.end_term(chair, by=clerk, on=D(2025, 1, 1))


def test_leaving_the_group_ends_every_term(clerk, board, ada):
    edit.add_member(board, ada, position("chair"), by=clerk, start_date=D(2026, 1, 1))
    edit.add_member(board, ada, position("member"), by=clerk, start_date=D(2026, 1, 1))
    ended = edit.end_membership(board, ada, by=clerk, on=D(2026, 5, 1))
    assert len(ended) == 2 and not edit.roster(clerk, board, D(2026, 5, 2))
    with pytest.raises(ValidationError):
        edit.end_membership(board, ada, by=clerk, on=D(2026, 6, 1))


def test_correct_a_term_and_reopen_it(clerk, board, ada):
    term = edit.add_member(board, ada, position("member"), by=clerk, start_date=D(2026, 1, 1), end_date=D(2026, 2, 1))
    edit.change_term(term, by=clerk, position=position("secretary"), start_date=D(2026, 1, 15))
    term.refresh_from_db()
    assert (term.position.code, term.start_date, term.end_date) == ("secretary", D(2026, 1, 15), D(2026, 2, 1))
    edit.change_term(term, by=clerk, clear_end=True)
    term.refresh_from_db()
    assert term.end_date is None


class _ApiClient:
    pk = 9


def test_an_api_client_edits_only_the_fields_open_to_tokens(board, ada):
    permissions = {
        "groups.view_group",
        "groups.view_groupmembership",
        "groups.change_group",
        "groups.add_groupmembership",
        "groups.change_groupmembership",
        "people.view_person",
    }
    client = api_client(_ApiClient(), permissions=permissions)
    edit.change_group(board, by=client, values={"description": "Policy body."})
    with pytest.raises(ValidationError):  # not a field of a group at all
        edit.change_group(board, by=client, values={"created_at": None})
    term = edit.add_member(board, ada, position(), by=client)
    assert events_for(term).first().pgh_context["api_client"] == 9
    reader = api_client(_ApiClient(), permissions={"groups.view_group", "groups.view_groupmembership"})
    with pytest.raises(PermissionDenied):
        edit.end_term(term, by=reader)


def test_a_scope_that_hides_the_group_refuses_the_write(board, ada):
    only_members = api_client(
        _ApiClient(), permissions={"groups.view_group", "groups.add_groupmembership"}, scopes=["no_such_scope"]
    )
    with pytest.raises(PermissionDenied):
        edit.add_member(board, ada, position(), by=only_members)
