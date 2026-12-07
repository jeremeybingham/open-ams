# SPDX-License-Identifier: AGPL-3.0-or-later
"""Staff notes, tasks and the one search box (#187, D-0205). Forms are posted with CSRF on. Names invented."""

import datetime

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.urls import reverse
from django.utils import timezone

from open_ams.attention import queue
from open_ams.groups.models import Group, GroupType
from open_ams.people.merge import merge_people
from open_ams.people.models import ContactType, EmailAddress, Organization, Person, Phone
from open_ams.permissions import staff
from open_ams.staffwork import edit, links, search
from open_ams.staffwork.models import Note, Task
from tests.people.test_staff_edit import post, staff_client
from tests.people.test_staff_views import make_user

pytestmark = pytest.mark.django_db


@pytest.fixture
def ada() -> Person:
    return Person.objects.create(given_name="Ada", family_name="Quill", member_number="1001")


@pytest.fixture
def office() -> Organization:
    return Organization.objects.create(name="Quill Realty", kind=Organization.Kind.OFFICE)


def subject(*roles: str, name: str = "clerk"):
    return staff(make_user(name, *roles))


# --- notes ---


def test_add_note_and_the_author_edits_within_the_window(ada):
    clerk = subject("membership")
    note = edit.add_note(clerk, ada, "  Called about renewal.  ")
    assert note.body == "Called about renewal." and note.author == clerk.user
    edit.edit_note(clerk, note, "Called; invoice sent.")
    note.created_at = timezone.now() - edit.NOTE_EDIT_WINDOW - datetime.timedelta(minutes=1)
    note.save()
    assert not edit.may_edit_note(clerk, note)
    other = subject("membership", name="other")
    assert not edit.may_edit_note(other, note)


def test_note_rules(ada, office):
    clerk = subject("membership")
    with pytest.raises(ValidationError):
        edit.add_note(clerk, ada, "   ")
    with pytest.raises(PermissionDenied):
        edit.add_note(subject("read_only", name="ro"), ada, "x")
    note = edit.add_note(clerk, office, "Moved.")
    assert note.organization == office and note.person is None
    with pytest.raises(PermissionDenied):
        edit.delete_note(subject("read_only", name="ro2"), note)
    edit.delete_note(clerk, note)
    assert not Note.objects.exists()


def test_pinned_notes_come_first(ada):
    clerk = subject("membership")
    first = edit.add_note(clerk, ada, "one")
    second = edit.add_note(clerk, ada, "two")
    edit.set_pinned(clerk, first, True)
    assert list(Note.objects.filter(person=ada)) == [first, second]


def test_notes_panel_on_the_member_page_and_the_forms(ada):
    client = staff_client("membership")
    done = post(client, reverse("open_ams_staffwork:note_add", args=["person", ada.pk]), {"body": "Likes email."})
    assert done.status_code == 302
    page = client.get(reverse("open_ams_people:member", args=[ada.pk])).text
    assert "Likes email." in page
    note = Note.objects.get()
    done = post(client, reverse("open_ams_staffwork:note_edit", args=[note.pk]), {"body": "Likes phone."})
    assert done.status_code == 302 and Note.objects.get().body == "Likes phone."
    done = post(client, reverse("open_ams_staffwork:note_delete", args=[note.pk]), {})
    assert done.status_code == 302 and not Note.objects.exists()


def test_notes_are_hidden_without_a_staff_role(ada):
    edit.add_note(subject("membership"), ada, "Private remark")
    from django.test import Client

    anon = Client()
    assert anon.get(reverse("open_ams_staffwork:tasks")).status_code in (302, 403)


# --- tasks ---


def test_task_lifecycle_and_link(ada):
    clerk = subject("membership")
    due = datetime.date(2026, 1, 5)
    task = edit.add_task(clerk, "Call Ada", assignee=clerk.user, due_date=due, link=ada)
    assert task.link == ada and task.assignee == clerk.user
    edit.complete_task(clerk, task)
    assert task.done and task.done_by == clerk.user
    edit.reopen_task(clerk, task)
    assert not task.done
    edit.change_task(clerk, task, title="Call Ada again", assignee=None, due_date=None)
    assert Task.objects.get().title == "Call Ada again"
    edit.delete_task(clerk, task)
    assert not Task.objects.exists()


def test_task_validation(ada):
    clerk = subject("membership")
    with pytest.raises(ValidationError):
        edit.add_task(clerk, " ")
    outsider = make_user("nobody")
    with pytest.raises(ValidationError):
        edit.add_task(clerk, "x", assignee=outsider)
    with pytest.raises(PermissionDenied):
        edit.add_task(subject("read_only", name="ro"), "x")


def test_merging_people_repoints_task_links(ada):
    bram = Person.objects.create(given_name="Bram", family_name="Okafor")
    clerk = subject("executive")
    task = edit.add_task(clerk, "Check", link=bram)
    merge_people(ada, bram, by=clerk)
    task.refresh_from_db()
    assert task.link == ada


def test_task_screens(ada):
    client = staff_client("membership")
    url = reverse("open_ams_staffwork:task_add") + f"?link=person:{ada.pk}"
    done = post(
        client, url, {"title": "Send packet", "due_date": "2026-03-01", "assignee": client.session["_auth_user_id"]}
    )
    assert done.status_code == 302
    task = Task.objects.get()
    assert task.link == ada and task.assignee is not None
    assert "Send packet" in client.get(reverse("open_ams_people:member", args=[ada.pk])).text
    assert "Send packet" in client.get(reverse("open_ams_staffwork:tasks")).text
    assert client.get(reverse("open_ams_staffwork:task", args=[task.pk])).status_code == 200
    done = post(client, reverse("open_ams_staffwork:task_edit", args=[task.pk]), {"title": "Send the packet"})
    assert done.status_code == 302
    page = client.get(reverse("open_ams_staffwork:task", args=[task.pk]))
    token = page.text.split('name="csrfmiddlewaretoken" value="', 1)[1].split('"', 1)[0]
    client.post(reverse("open_ams_staffwork:task_done", args=[task.pk]), {"csrfmiddlewaretoken": token})
    task.refresh_from_db()
    assert task.done


def test_overdue_tasks_reach_needs_attention(ada):
    clerk = subject("membership")
    edit.add_task(clerk, "Late", due_date=datetime.date(2000, 1, 1), assignee=clerk.user)
    edit.add_task(clerk, "Later", due_date=datetime.date(2999, 1, 1), assignee=clerk.user)
    items, _unavailable = queue(clerk, ["overdue_tasks"])
    assert len(items) == 1 and "Late" not in str(items[0])


def test_dashboard_tile_lists_my_tasks(ada):
    client = staff_client("membership")
    me = get_user_model().objects.get(email="clerk@example.org")
    edit.add_task(staff(me), "Phone the board", assignee=me)
    page = client.get(reverse("wagtailadmin_home"))
    assert page.status_code == 200 and "Phone the board" in page.text


# --- search ---


def test_search_finds_by_name_email_phone_and_number(ada, office):
    EmailAddress.objects.create(
        person=ada, email="ada@quill.example", type=ContactType.objects.get(kind="email", code="business")
    )
    Phone.objects.create(
        person=ada, number="+1 555 010 4477", type=ContactType.objects.get(kind="phone", code="mobile")
    )
    clerk = subject("membership")

    def titles(text):
        return [r.title for _p, rs in search.find(clerk, text) for r in rs]

    assert "Ada Quill" in titles("ada qui")
    assert "Ada Quill" in titles("1001")
    assert "Ada Quill" in titles("ada@quill")
    assert "Ada Quill" in titles("555-010-4477")
    assert "Quill Realty" in titles("quill")
    assert titles("a") == []


def test_search_box_goes_straight_to_the_one_match(ada):
    client = staff_client("membership")
    done = client.get(reverse("open_ams_staffwork:search"), {"q": "1001"})
    assert done.status_code == 302 and done.url == reverse("open_ams_people:member", args=[ada.pk])
    Person.objects.create(given_name="Ana", family_name="Quill")
    many = client.get(reverse("open_ams_staffwork:search"), {"q": "quill"})
    assert many.status_code == 200 and "Ada Quill" in many.text


def test_search_respects_permission(ada):
    nobody = staff(make_user("nobody"))
    assert not search.usable(nobody)
    assert search.find(nobody, "quill") == []


def test_extra_provider_registers(ada):
    clerk = subject("membership")
    try:
        search.register_provider(
            search.Provider("extra", "Extra", "people.view_person", lambda s, t: [search.Result("Hit", "/x/")])
        )
        assert any(r.title == "Hit" for _p, rs in search.find(clerk, "zzz") for r in rs)
    finally:
        search._providers.pop("extra")


def test_task_list_and_page_name_the_record(ada, office):
    """#202: "About" said only "Person"."""
    client = staff_client("membership")
    clerk = staff(get_user_model().objects.get(email="clerk@example.org"))
    task = edit.add_task(clerk, "Call", assignee=clerk.user, link=ada)
    edit.add_task(clerk, "Visit", assignee=clerk.user, link=office)
    member = reverse("open_ams_people:member", args=[ada.pk])
    listing = client.get(reverse("open_ams_staffwork:tasks")).text
    assert f'<a href="{member}">Ada Quill</a>' in listing
    organization = reverse("open_ams_people:organization", args=[office.pk])
    assert f'<a href="{organization}">Quill Realty</a>' in listing
    page = client.get(reverse("open_ams_staffwork:task", args=[task.pk])).text
    assert f'<a href="{member}">Ada Quill</a>' in page
    assert links.resolve(staff(make_user("nobody")), task.link_type_id, task.link_id) is None


def test_search_finds_groups(ada):
    """#202: the search box found no groups."""
    kind = GroupType.objects.get(code="committee")
    group = Group.objects.create(name="Education Committee", type=kind)
    url = reverse("open_ams_groups:group", args=[group.pk])
    found = search.find(subject("read_only", name="ro"), "education")
    assert [(r.title, r.url, r.detail) for _p, rs in found for r in rs] == [("Education Committee", url, kind.label)]
    assert search.find(staff(make_user("nobody")), "education") == []
    done = staff_client("membership").get(reverse("open_ams_staffwork:search"), {"q": "education"})
    assert done.status_code == 302 and done.url == url


def test_tasks_and_notes_name_staff_by_name(ada):
    """Assignee, author and "done by" show the staff member's name, as the assignee list does (#213)."""
    client = staff_client("membership")
    get_user_model().objects.filter(pk=client.session["_auth_user_id"]).update(first_name="Rosa", last_name="Lind")
    clerk = get_user_model().objects.get(pk=client.session["_auth_user_id"])
    edit.add_note(staff(clerk), ada, "Likes email.")
    task = edit.add_task(staff(clerk), title="Send packet", link=ada, assignee=clerk)
    pages = [
        client.get(reverse("open_ams_people:member", args=[ada.pk])).text,
        client.get(reverse("open_ams_staffwork:tasks")).text,
        client.get(reverse("open_ams_staffwork:task", args=[task.pk])).text,
    ]
    for page in pages:
        assert "Rosa Lind" in page and "clerk@example.org" not in page
