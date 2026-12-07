# SPDX-License-Identifier: AGPL-3.0-or-later
"""Reading and writing groups and their terms through the API (#186, D-0172, D-0204). Names are invented."""

import pytest

from open_ams.groups.models import Group, GroupMembership, GroupType, Position
from open_ams.history import events_for
from open_ams.people.models import Person
from tests.api.test_api import make
from tests.memberships.test_memberships import make_user

pytestmark = pytest.mark.django_db

WRITE = {"groups": "write", "people": "read"}


@pytest.fixture
def owner():
    return make_user("clerk", "executive")


@pytest.fixture
def ada() -> Person:
    return Person.objects.create(given_name="Ada", family_name="Quill")


@pytest.fixture
def board() -> Group:
    return Group.objects.create(name="Board", type=GroupType.objects.get(code="board"))


def send(client, method: str, url: str, body: dict | None = None, **auth):
    return getattr(client, method)(url, body, content_type="application/json", **auth)


def test_read_groups_and_their_roster(client, owner, ada, board):
    _record, auth = make(owner, access={"groups": "read", "people": "read"})
    GroupMembership.objects.create(group=board, person=ada, position=Position.objects.get(code="member"))
    listing = client.get("/api/v1/groups/", **auth)
    assert listing.status_code == 200, listing.content
    assert [row["name"] for row in listing.json()["results"]] == ["Board"]
    one = client.get(f"/api/v1/groups/{board.uuid}/", **auth)
    assert one.status_code == 200 and one.json()["type_code"] == "board"
    roster = client.get(f"/api/v1/groups/{board.uuid}/members/", **auth)
    assert roster.status_code == 200
    (term,) = roster.json()
    assert term["person"] == str(ada.uuid) and term["position_code"] == "member"


def test_a_read_only_client_may_not_write(client, owner, board):
    _record, auth = make(owner, access={"groups": "read", "people": "read"})
    answer = send(client, "post", "/api/v1/groups/", {"name": "Audit", "type": "board"}, **auth)
    assert answer.status_code == 403
    assert Group.objects.count() == 1


def test_add_and_change_a_group(client, owner):
    record, auth = make(owner, access=WRITE)
    answer = send(client, "post", "/api/v1/groups/", {"name": "Audit", "type": "committee"}, **auth)
    assert answer.status_code == 201, answer.content
    group = Group.objects.get(uuid=answer.json()["uuid"])
    assert events_for(group).first().pgh_context["api_client"] == record.pk
    answer = send(client, "patch", f"/api/v1/groups/{group.uuid}/", {"description": "Checks the books."}, **auth)
    assert answer.status_code == 200 and answer.json()["description"] == "Checks the books."
    assert Group.objects.get(pk=group.pk).name == "Audit"


def test_a_term_is_added_ended_and_reopened(client, owner, ada, board):
    _record, auth = make(owner, access=WRITE)
    url = f"/api/v1/groups/{board.uuid}/members/"
    answer = send(client, "post", url, {"person": str(ada.uuid), "position": "member"}, **auth)
    assert answer.status_code == 201, answer.content
    term_id = answer.json()["id"]
    ended = send(client, "patch", f"{url}{term_id}/", {"end_date": "2030-01-01"}, **auth)
    assert ended.status_code == 200 and ended.json()["end_date"] == "2030-01-01"
    reopened = send(client, "patch", f"{url}{term_id}/", {"end_date": None}, **auth)
    assert reopened.status_code == 200 and GroupMembership.objects.get(pk=term_id).end_date is None


def test_bad_data_is_422_and_unknown_things_404(client, owner, ada, board):
    _record, auth = make(owner, access=WRITE)
    url = f"/api/v1/groups/{board.uuid}/members/"
    assert send(client, "post", url, {"person": str(ada.uuid), "position": "no_such"}, **auth).status_code in (404, 422)
    assert send(client, "post", "/api/v1/groups/", {"name": "", "type": "board"}, **auth).status_code == 422
    assert send(client, "patch", f"{url}999999/", {"end_date": None}, **auth).status_code == 404


def test_a_scoped_client_writes_only_within_its_scope(client, owner, ada, board):
    _record, auth = make(owner, access=WRITE, record_scopes=["no_such_scope"])
    answer = send(
        client, "post", f"/api/v1/groups/{board.uuid}/members/", {"person": str(ada.uuid), "position": "member"}, **auth
    )
    assert answer.status_code == 404
    assert GroupMembership.objects.count() == 0


def test_a_wrong_group_type_or_position_is_answered_with_the_valid_ones(client, owner, ada, board):
    _record, auth = make(owner, access=WRITE)
    answer = send(client, "post", "/api/v1/groups/", {"name": "Audit", "type": "panel"}, **auth)
    (message,) = answer.json()["detail"]["type"]
    assert answer.status_code == 422 and "Valid codes:" in message and "committee" in message
    url = f"/api/v1/groups/{board.uuid}/members/"
    answer = send(client, "post", url, {"person": str(ada.uuid), "position": "no_such"}, **auth)
    (message,) = answer.json()["detail"]["position"]
    assert answer.status_code == 422 and "Valid codes:" in message and "chair" in message
