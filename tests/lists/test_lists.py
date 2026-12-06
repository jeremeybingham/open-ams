# SPDX-License-Identifier: AGPL-3.0-or-later
"""Saved lists and bulk actions (#77, D-0071, D-0170): who sees a list, the reader's permissions on rows and fields,
static lists, exports and their records, the editor, the bulk actions with their confirmation step, merges and the
staff screens. Names are invented."""

import csv
import datetime
import io

import pytest
from django.contrib.auth.models import Group as Role
from django.core.exceptions import ValidationError
from django.http import QueryDict
from django.test import override_settings
from django.urls import reverse
from openpyxl import load_workbook

from open_ams import permissions, reporting
from open_ams.core.models import SensitiveField
from open_ams.groups.models import Group, GroupMembership, GroupType, Position
from open_ams.history.models import AccessRecord
from open_ams.lists import actions, editor, service
from open_ams.lists.models import BulkActionRun, Kind, PersonTag, SavedList, SavedListRow, Sharing, Tag
from open_ams.lists.service import ListRefused
from open_ams.memberships.models import Membership, MembershipBatch, MembershipType, Status, StatusReason
from open_ams.people.merge import merge_people
from open_ams.people.models import Organization, Person
from open_ams.permissions import staff
from open_ams.reporting import filters
from open_ams.reporting.checks import problems
from tests.helpers import with_mfa
from tests.memberships.test_memberships import make_user

pytestmark = pytest.mark.django_db

D = datetime.date
EVERYONE = {"version": 1, "filter": {"all": []}}


def where(*conditions, match="all") -> dict:
    return {"version": 1, "filter": {match: list(conditions)}}


@pytest.fixture(autouse=True)
def birth_dates_on():
    SensitiveField.objects.create(source="people", field="birth_date")  # sensitive: hidden until turned on (D-0101)


@pytest.fixture
def folk():
    return [
        Person.objects.create(given_name="Ada", family_name="Quill", birth_date=D(1980, 6, 15)),
        Person.objects.create(given_name="Ben", family_name="Rook", birth_date=D(1990, 1, 2)),
        Person.objects.create(given_name="Cal", family_name="=SUM(A1)"),
    ]


@pytest.fixture
def clerk():
    return make_user("clerk", "executive")  # sees birth dates (the sensitive-data permission)


@pytest.fixture
def counter():
    return make_user("counter", "accounting")


def make_list(owner, *, definition=EVERYONE, columns=("given_name", "family_name"), **fields) -> SavedList:
    return SavedList.objects.create(
        name="Board invitations", source="people", definition=definition, columns=list(columns), owner=owner, **fields
    )


def names(subject, saved_list) -> set[str]:
    return set(service.rows(subject, saved_list).values_list("given_name", flat=True))


def test_the_catalogue_and_permissions_pass_their_checks():
    assert problems(reporting.catalogue) == []
    from open_ams.permissions.checks import problems as permission_problems

    assert permission_problems(permissions.service) == []


def test_tags_are_reachable_from_people(folk, clerk):
    tag = Tag.objects.create(code="gala", label="Gala 2027")
    PersonTag.objects.create(person=folk[0], tag=tag)
    found = make_list(clerk, definition=where({"field": "tags.tag_code", "op": "eq", "value": "gala"}))
    assert names(staff(clerk), found) == {"Ada"}


# --- who sees a list ---


def test_lists_are_private_shared_with_roles_or_with_all_staff(clerk, counter):
    mine = make_list(clerk)
    for_accounting = make_list(clerk, sharing=Sharing.ROLES)
    for_accounting.roles.add(Role.objects.get(role__starter="accounting"))
    for_staff = make_list(clerk, sharing=Sharing.STAFF)
    assert set(service.visible_lists(clerk)) == {mine, for_accounting, for_staff}
    assert set(service.visible_lists(counter)) == {for_accounting, for_staff}
    assert set(service.visible_lists(make_user("teacher", "education"))) == {for_staff}
    assert list(service.visible_lists(make_user("nobody"))) == []
    assert service.may_change(clerk, for_staff) and not service.may_change(counter, for_staff)


# --- checking and the reader's permissions ---


def test_check_gives_canonical_columns_and_refuses_what_the_reader_may_not_see(clerk, counter):
    filt, cols = service.check(staff(clerk), "people", where({"field": "birth_date", "op": "empty"}), ["name", "name"])
    assert cols == ["name"] and filt["filter"]["all"][0]["field"] == "birth_date"
    with pytest.raises(ValidationError):  # accounting may not see birth dates
        service.check(staff(counter), "people", where({"field": "birth_date", "op": "empty"}), ["name"])
    with pytest.raises(ValidationError):
        service.check(staff(counter), "people", EVERYONE, ["birth_date"])
    with pytest.raises(ValidationError):
        service.check(staff(clerk), "people", EVERYONE, [])
    with pytest.raises(ValidationError):
        service.check(staff(clerk), "nowhere", EVERYONE, ["name"])


def test_a_shared_list_runs_with_the_readers_permissions(folk, clerk, counter):
    shared = make_list(
        clerk, sharing=Sharing.STAFF, definition=where({"field": "birth_date", "op": "before", "value": "1985-01-01"}),
        columns=("given_name", "birth_date"),
    )  # fmt: skip
    assert names(staff(clerk), shared) == {"Ada"}
    with pytest.raises(ListRefused):  # filtering on a hidden field would tell the reader something about it
        service.rows(staff(counter), shared)
    plain = make_list(clerk, sharing=Sharing.STAFF, columns=("given_name", "birth_date"))
    assert [c.path for c in service.columns(staff(counter), "people", plain.columns)] == ["given_name"]
    assert len(service.columns(staff(clerk), "people", plain.columns)) == 2


def test_many_related_values_share_one_cell_and_rows_are_not_repeated(folk, clerk):
    for code in ("gala", "golf"):
        PersonTag.objects.create(person=folk[0], tag=Tag.objects.create(code=code, label=code.title()))
    found = make_list(clerk, columns=("given_name", "tags.tag"))
    cols = service.columns(staff(clerk), "people", found.columns)
    table = {row[1]: row[2] for row in service.values(service.rows(staff(clerk), found), cols)}
    assert len(table) == 3 and table["Ada"] == "Gala, Golf" and table["Ben"] is None


# --- static lists ---


def test_a_static_list_keeps_the_rows_found_and_shows_their_values_today(folk, clerk):
    found = make_list(
        clerk, kind=Kind.STATIC, definition=where({"field": "family_name", "op": "starts_with", "value": "Q"})
    )
    assert service.take_snapshot(staff(clerk), found) == 1 and found.snapshot_at is not None
    Person.objects.create(given_name="Dee", family_name="Quince")
    Person.objects.filter(pk=folk[0].pk).update(given_name="Adah", family_name="Rook")
    assert names(staff(clerk), found) == {"Adah"}
    assert service.take_snapshot(staff(clerk), found) == 1
    assert names(staff(clerk), found) == {"Dee"}


# --- exports ---


def test_csv_export_is_logged_and_never_holds_a_formula(client, folk, clerk):
    found = make_list(clerk)
    client.force_login(with_mfa(clerk))
    response = client.get(reverse("open_ams_lists:export", args=[found.pk, "csv"]))
    text = b"".join(response.streaming_content).decode()
    assert text.startswith("﻿")
    rows = list(csv.reader(io.StringIO(text.lstrip("﻿"))))
    assert len(rows) == 4 and "'=SUM(A1)" in [r[1] for r in rows]
    record = AccessRecord.objects.get(action="export_csv")
    assert (record.user, record.target) == (clerk, f"list:{found.pk}")


def test_excel_export(client, folk, clerk):
    found = make_list(clerk, columns=("given_name", "birth_date"))
    client.force_login(with_mfa(clerk))
    response = client.get(reverse("open_ams_lists:export", args=[found.pk, "xlsx"]))
    sheet = load_workbook(io.BytesIO(response.content)).active
    values = list(sheet.values)
    assert len(values[0]) == 2
    assert len(values) == 4 and AccessRecord.objects.filter(action="export_xlsx").count() == 1


def test_the_list_screen_has_one_action_bar_with_export_and_more_menus(client, folk, clerk):
    found = make_list(clerk, kind=Kind.STATIC)
    service.take_snapshot(staff(clerk), found)
    client.force_login(with_mfa(clerk))
    page = client.get(reverse("open_ams_lists:list", args=[found.pk])).content.decode()
    bar = page.split('class="oams-actions"', 1)[1]
    for kind in ("csv", "xlsx", "json", "ndjson"):
        assert reverse("open_ams_lists:export", args=[found.pk, kind]) in bar
    assert 'form="oams-snapshot"' in bar and 'form="oams-delete"' in bar and "More" in bar
    assert ">Given name<" in page  # headings in sentence case (#159)


def test_read_only_staff_may_not_export(client, folk):
    reader = make_user("reader", "read_only")
    found = make_list(reader)
    client.force_login(with_mfa(reader))
    client.get(reverse("open_ams_lists:export", args=[found.pk, "csv"]))
    assert not AccessRecord.objects.filter(action="export_csv").exists()
    page = client.get(reverse("open_ams_lists:list", args=[found.pk])).content
    assert reverse("open_ams_lists:export", args=[found.pk, "csv"]).encode() not in page


# --- the editor ---


def test_the_editor_turns_posted_fields_into_a_definition_and_back():
    post = QueryDict(mutable=True)
    post.update({"match": "all", "groups": "1", "group-1-match": "any", "conds": "4", "cols": "2"})
    post.update({"cond-0-group": "0", "cond-0-field": "family_name", "cond-0-op": "in", "cond-0-value": "Quill, Rook"})
    post.update({"cond-1-group": "1", "cond-1-field": "birth_date", "cond-1-op": "on", "cond-1-relative": "last_days",
                 "cond-1-arg": "30"})  # fmt: skip
    post.update({"cond-2-group": "1", "cond-2-field": "memberships.status", "cond-2-op": "in"})
    post.setlist("cond-2-value", ["active", "lapsed"])
    post.update({"cond-3-field": "given_name", "cond-3-op": "eq", "cond-3-value": "x", "cond-3-remove": "1"})
    post.update({"col-0": "name", "col-1": "birth_date"})
    state = editor.from_post(post, "people")
    made = editor.definition(state)
    assert made == {"version": 1, "filter": {"all": [
        {"field": "family_name", "op": "in", "value": ["Quill", "Rook"]},
        {"any": [
            {"field": "birth_date", "op": "on", "value": {"relative": "last_days", "arg": "30"}},
            {"field": "memberships.status", "op": "in", "value": ["active", "lapsed"]},
        ]},
    ]}}  # fmt: skip
    checked, _columns = service.check(staff(make_user("boss", "executive")), "people", made, state.columns)
    again = editor.from_definition(checked, state.columns, "people")
    canonical = filters.normalize(editor.definition(again), "people")
    assert canonical["filter"]["all"][1]["any"][0]["value"] == {"relative": "last_days", "arg": 30}
    editor.apply_button(again, "add_group")
    editor.apply_button(again, "add_condition:1")
    assert again.group_matches == ["all", "any", "any"] and len(again.conditions) == 5


# --- bulk actions ---


def act(client, found, key, data) -> None:
    url = reverse("open_ams_lists:action", args=[found.pk, key])
    review = client.post(url, data)
    assert review.status_code == 200 and b"confirm" in review.content.lower()
    done = client.post(url, data | {"confirm": "yes"})
    assert done.status_code == 302


def test_tagging_needs_the_staff_member_to_confirm(client, folk, clerk):
    found = make_list(clerk, definition=where({"field": "family_name", "op": "ne", "value": "Rook"}))
    client.force_login(with_mfa(clerk))
    url = reverse("open_ams_lists:action", args=[found.pk, "add_tag"])
    client.post(url, {"new_tag": "Gala 2027"})
    assert not PersonTag.objects.exists()  # shown the review, nothing done yet
    act(client, found, "add_tag", {"new_tag": "Gala 2027"})
    tag = Tag.objects.get(label="Gala 2027")
    assert tag.code == "gala_2027" and PersonTag.objects.filter(tag=tag).count() == 2
    act(client, found, "add_tag", {"tag": tag.pk})  # people who have it already are left as they are
    assert PersonTag.objects.count() == 2
    act(client, found, "remove_tag", {"tag": tag.pk})
    assert not PersonTag.objects.exists()
    runs = list(BulkActionRun.objects.order_by("pk").values_list("action", "rows", "changed"))
    assert runs == [("add_tag", 2, 2), ("add_tag", 2, 0), ("remove_tag", 2, 2)]


def test_staff_without_tagging_rights_get_no_tag_actions(folk, counter):
    assert {a.key for a in actions.actions_for(staff(counter), "people")} >= set() and not any(
        a.key in ("add_tag", "remove_tag") for a in actions.actions_for(staff(counter), "people")
    )
    with pytest.raises(ValidationError):
        actions.run(
            actions.get_action("add_tag"), Person.objects.all(), {"tag": None}, by=counter, subject=staff(counter)
        )


def test_add_to_a_group_leaves_people_who_already_hold_the_position(folk, clerk):
    board = Group.objects.create(name="Board of Directors", type=GroupType.objects.get(code="board"))
    seat = Position.objects.get(code="member")
    GroupMembership.objects.create(group=board, position=seat, person=folk[0], start_date=D(2026, 1, 1))
    data = {"group": board, "position": seat, "start_date": D(2026, 7, 1), "end_date": None}
    result = actions.run(actions.get_action("add_to_group"), Person.objects.all(), data, by=clerk, subject=staff(clerk))
    assert result.changed == 2 and GroupMembership.objects.filter(group=board).count() == 3


@override_settings(ASSOCIATION_UUID=None)
def test_the_membership_action_only_prepares_a_batch(folk, clerk):
    here = Organization.objects.create(name="Riverbend Area Association", kind=Organization.Kind.ASSOCIATION)
    regular = MembershipType.objects.create(code="regular", label="Regular")
    for person in folk[:2]:
        Membership.objects.create(
            type=regular, person=person, association=here, joined_on=D(2020, 1, 1), status=Status.ACTIVE
        )
    data = {
        "title": "Unpaid dues", "to_status": Status.SUSPENDED, "reason": StatusReason.objects.get(code="sanction"),
        "effective_on": D(2026, 7, 1), "note": "", "types": [],
    }  # fmt: skip
    with override_settings(ASSOCIATION_UUID=here.uuid):
        result = actions.run(
            actions.get_action("membership_batch"), Person.objects.all(), data, by=make_user("boss", "executive"),
            subject=staff(make_user("chief", "executive")),
        )  # fmt: skip
    batch = MembershipBatch.objects.get()
    assert result.changed == 2 and result.next_url.endswith(f"/{batch.pk}/")
    assert batch.state == MembershipBatch.State.PREPARED
    assert set(Membership.objects.values_list("status", flat=True)) == {Status.ACTIVE}


# --- merges ---


def test_a_merge_moves_tags_and_static_rows(folk, clerk):
    ada, ben, _cal = folk
    gala, golf = Tag.objects.create(code="gala", label="Gala"), Tag.objects.create(code="golf", label="Golf")
    PersonTag.objects.create(person=ada, tag=gala)
    PersonTag.objects.create(person=ben, tag=gala)
    PersonTag.objects.create(person=ben, tag=golf)
    both = make_list(clerk, kind=Kind.STATIC)
    service.take_snapshot(staff(clerk), both)
    merge_people(ada, ben, by=staff(make_user("boss", "executive")))
    assert set(PersonTag.objects.filter(person=ada).values_list("tag__code", flat=True)) == {"gala", "golf"}
    assert set(SavedListRow.objects.filter(saved_list=both).values_list("row_pk", flat=True)) == {ada.pk, folk[2].pk}


# --- screens ---


def test_make_a_list_on_the_editor_screen(client, folk, clerk):
    client.force_login(with_mfa(clerk))
    assert client.get(reverse("open_ams_lists:new")).status_code == 200
    base = {
        "name": "Q people", "source": "people", "previous_source": "people", "kind": "dynamic", "sharing": "private",
        "match": "all", "groups": "0", "conds": "1", "cond-0-group": "0", "cond-0-field": "family_name",
        "cond-0-op": "starts_with", "cond-0-value": "Q", "cols": "1", "col-0": "name",
    }  # fmt: skip
    counted = client.post(reverse("open_ams_lists:new"), base | {"do": "refresh"})
    assert counted.status_code == 200 and b"1 row found" in counted.content and not SavedList.objects.exists()
    added = client.post(reverse("open_ams_lists:new"), base | {"do": "add_condition:0"})
    assert b"cond-1-field" in added.content
    saved = client.post(reverse("open_ams_lists:new"), base | {"do": "save", "kind": "static", "new_folder": "Events"})
    found = SavedList.objects.get()
    assert saved["Location"] == reverse("open_ams_lists:list", args=[found.pk])
    assert (found.owner, found.folder.name, found.static, found.rows.count()) == (clerk, "Events", True, 1)
    page = client.get(saved["Location"])
    assert page.status_code == 200 and b"Quill" in page.content and b"Rook" not in page.content
    index = client.get(reverse("open_ams_lists:index"))
    assert b"Q people" in index.content and b"Events" in index.content


def test_only_the_owner_changes_or_deletes_a_shared_list(client, folk, clerk):
    shared = make_list(clerk, sharing=Sharing.STAFF)
    other = make_user("other", "membership")
    client.force_login(with_mfa(other))
    assert client.get(reverse("open_ams_lists:list", args=[shared.pk])).status_code == 200
    client.post(reverse("open_ams_lists:edit", args=[shared.pk]), {"do": "save", "name": "Mine now"})
    client.post(reverse("open_ams_lists:delete", args=[shared.pk]))
    shared.refresh_from_db()
    assert shared.name == "Board invitations"
    private = make_list(clerk)
    assert client.get(reverse("open_ams_lists:list", args=[private.pk])).status_code == 404
    client.force_login(with_mfa(clerk))
    client.post(reverse("open_ams_lists:delete", args=[shared.pk]))
    assert not SavedList.objects.filter(pk=shared.pk).exists()


def test_a_refused_list_shows_why_and_no_rows(client, folk, clerk, counter):
    shared = make_list(clerk, sharing=Sharing.STAFF, definition=where({"field": "birth_date", "op": "empty"}))
    client.force_login(with_mfa(counter))
    page = client.get(reverse("open_ams_lists:list", args=[shared.pk]))
    assert page.status_code == 200 and b"may not see" in page.content and b"Quarry" not in page.content
