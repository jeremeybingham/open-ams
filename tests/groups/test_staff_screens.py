# SPDX-License-Identifier: AGPL-3.0-or-later
"""The staff group screens (#186): list, group page with the roster as of a date, add and edit a group, add a person,
correct, end and leave, and the member page's groups panel. Posted with CSRF checks on. Names are invented."""

import datetime

import pytest
from django.urls import reverse

from open_ams.groups.models import Group, GroupMembership, GroupType, Position
from open_ams.people.models import Person
from tests.people.test_staff_edit import post, staff_client

pytestmark = pytest.mark.django_db

D = datetime.date


@pytest.fixture
def ada() -> Person:
    return Person.objects.create(given_name="Ada", family_name="Quill", member_number="1001")


@pytest.fixture
def board() -> Group:
    return Group.objects.create(name="Board", type=GroupType.objects.get(code="board"))


@pytest.fixture
def term(board, ada) -> GroupMembership:
    return GroupMembership.objects.create(
        group=board, person=ada, position=Position.objects.get(code="member"), start_date=D(2020, 1, 1)
    )


def test_the_list_shows_groups_and_the_add_link(board, term):
    client = staff_client("membership")
    page = client.get(reverse("open_ams_groups:list"))
    assert page.status_code == 200
    assert "Board" in page.text and reverse("open_ams_groups:add") in page.text


def test_the_list_filters_ended_groups(board):
    Group.objects.create(name="Old Panel", type=board.type, end_date=D(2020, 1, 1))
    client = staff_client("membership")
    both = client.get(reverse("open_ams_groups:list")).text
    assert "Board" in both and "Old Panel" in both
    ended = client.get(reverse("open_ams_groups:list"), {"state": "ended"}).text
    assert "Old Panel" in ended and reverse("open_ams_groups:group", args=[board.pk]) not in ended


def test_the_group_page_shows_the_roster_on_a_date(board, term):
    client = staff_client("membership")
    url = reverse("open_ams_groups:group", args=[board.pk])
    now = client.get(url).text
    assert "Ada Quill" in now and reverse("open_ams_groups:term_edit", args=[term.pk]) in now
    assert reverse("open_ams_groups:member_search", args=[board.pk]) in now
    before = client.get(url, {"on": "2019-06-01"}).text
    assert "Ada Quill" not in before.split("Other terms")[0]


def test_add_and_edit_a_group():
    client = staff_client("membership")
    type_ = GroupType.objects.get(code="committee")
    done = post(client, reverse("open_ams_groups:add"), {"name": "Audit", "type": type_.pk, "visibility": "staff"})
    assert done.status_code == 302, done.text if hasattr(done, "text") else done
    group = Group.objects.get(name="Audit")
    done = post(
        client,
        reverse("open_ams_groups:edit", args=[group.pk]),
        {"name": "Audit panel", "type": type_.pk, "visibility": "staff"},
    )
    assert done.status_code == 302 and Group.objects.get(pk=group.pk).name == "Audit panel"


def test_add_a_person_by_search_then_correct_and_end_the_term(board, ada):
    client = staff_client("membership")
    search = client.get(reverse("open_ams_groups:member_search", args=[board.pk]), {"q": "Quill"}).text
    add_url = reverse("open_ams_groups:member_add", args=[board.pk, ada.pk])
    assert add_url in search
    # A full name finds the person too (#202: the whole text was matched against each name part).
    full = client.get(reverse("open_ams_groups:member_search", args=[board.pk]), {"q": "ada quill"}).text
    assert add_url in full
    member = Position.objects.get(code="member")
    done = post(client, add_url, {"position": member.pk, "start_date": "2024-01-01"})
    assert done.status_code == 302
    term = GroupMembership.objects.get(group=board, person=ada)
    assert term.start_date == D(2024, 1, 1) and term.end_date is None
    done = post(
        client,
        reverse("open_ams_groups:term_edit", args=[term.pk]),
        {"position": member.pk, "start_date": "2024-02-01"},
    )
    assert done.status_code == 302 and GroupMembership.objects.get(pk=term.pk).start_date == D(2024, 2, 1)
    done = post(client, reverse("open_ams_groups:term_end", args=[term.pk]), {"end_date": "2025-01-01"})
    assert done.status_code == 302 and GroupMembership.objects.get(pk=term.pk).end_date == D(2025, 1, 1)


def test_leave_ends_every_term_in_force(board, ada, term):
    client = staff_client("membership")
    done = post(client, reverse("open_ams_groups:leave", args=[board.pk, ada.pk]), {"end_date": "2025-06-30"})
    assert done.status_code == 302 and GroupMembership.objects.get(pk=term.pk).end_date == D(2025, 6, 30)


def test_add_a_group_from_the_member_page(board, ada):
    client = staff_client("membership")
    member_page = client.get(reverse("open_ams_people:member", args=[ada.pk])).text
    url = reverse("open_ams_groups:person_add", args=[ada.pk])
    assert url in member_page
    member = Position.objects.get(code="member")
    done = post(client, url, {"group": board.pk, "position": member.pk, "start_date": "2024-01-01"})
    assert done.status_code == 302 and GroupMembership.objects.filter(group=board, person=ada).exists()


def test_a_read_only_role_sees_no_action_links(board, ada, term):
    client = staff_client("read_only")
    page = client.get(reverse("open_ams_groups:group", args=[board.pk])).text
    assert "Ada Quill" in page
    for name, args in (("member_search", [board.pk]), ("edit", [board.pk]), ("term_edit", [term.pk])):
        assert reverse(f"open_ams_groups:{name}", args=args) not in page
    for url in (reverse("open_ams_groups:add"), reverse("open_ams_groups:term_edit", args=[term.pk])):
        assert client.get(url).status_code == 302 and client.get(url).url == "/admin/"  # Wagtail's "no permission"
