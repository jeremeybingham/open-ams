# SPDX-License-Identifier: AGPL-3.0-or-later
"""Duplicates and merge (D-0030, D-0135): matching rules, flagged pairs, the merge service, UUID redirects, merged
history, signals and the groups conflict check. Names, numbers and addresses are invented."""

import datetime

import pytest
from django.contrib.auth.models import Group as Role
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.test import override_settings

from open_ams import reporting
from open_ams.accounts.models import User
from open_ams.groups.models import Group, GroupMembership, GroupType, Position
from open_ams.notifications.models import Message
from open_ams.people import duplicates, tasks
from open_ams.people.merge import history_of, merge_people, person_merged, resolve_person
from open_ams.people.models import (
    Address,
    ContactType,
    DuplicatePair,
    EmailAddress,
    Organization,
    Person,
    PersonMerge,
    Phone,
    Relationship,
    RelationshipRole,
)
from open_ams.permissions import staff
from open_ams.reporting.checks import check_field

pytestmark = pytest.mark.django_db
D = datetime.date


def make_user(name: str, *roles: str) -> User:
    user = User.objects.create_user(f"{name}@example.org", password="a long passphrase here")
    for role in roles:
        user.groups.add(Role.objects.get(role__starter=role))
    return User.objects.get(pk=user.pk)


def email(person: Person, address: str, *, preferred: bool = False) -> EmailAddress:
    kind = ContactType.objects.get(kind="email", code="home")
    return EmailAddress.objects.create(person=person, type=kind, email=address, is_preferred=preferred)


def phone(person: Person, number: str) -> Phone:
    return Phone.objects.create(person=person, type=ContactType.objects.get(kind="phone", code="mobile"), number=number)


@pytest.fixture
def clerk():
    return staff(make_user("clerk", "membership"))


@pytest.fixture
def ada() -> Person:
    return Person.objects.create(given_name="Ada", family_name="Quill", member_number="1001")


@pytest.fixture
def ada_again() -> Person:
    return Person.objects.create(given_name="Adda", middle_name="M", family_name="Quill", birth_date=D(1980, 5, 1))


# --- matching rules ---


def test_the_rules_find_similar_names_shared_emails_and_shared_phones(ada, ada_again):
    other = Person.objects.create(given_name="Bram", family_name="Okafor")
    email(ada, "ada@example.org")
    email(other, "ADA@example.org")
    phone(ada_again, "+1 (555) 010-0199")
    phone(other, "15550100199")
    found = {(m.a, m.b): m for m in duplicates.find_duplicates()}
    pair = found[(ada.pk, ada_again.pk)]
    assert pair.similar_name and not pair.same_email and 0.6 <= pair.name_similarity < 1
    assert found[(ada.pk, other.pk)].same_email and not found[(ada.pk, other.pk)].similar_name
    assert found[(ada_again.pk, other.pk)].same_phone
    assert len(found) == 3


def test_short_phone_numbers_and_unlike_names_are_not_matched(ada):
    other = Person.objects.create(given_name="Bram", family_name="Okafor")
    phone(ada, "112")
    phone(other, "112")
    assert duplicates.find_duplicates() == []


def test_the_rules_and_the_name_threshold_are_settings(ada, ada_again):
    with override_settings(DUPLICATE_RULES=("email", "phone")):
        assert duplicates.find_duplicates() == []
    with override_settings(DUPLICATE_NAME_SIMILARITY=0.95):
        assert duplicates.find_duplicates() == []


def test_one_person_can_be_checked_against_everyone(ada, ada_again):
    third = Person.objects.create(given_name="Adda", family_name="Quil")
    Person.objects.create(given_name="Bram", family_name="Okafor")
    mine = duplicates.find_duplicates(ada_again)
    assert {(m.a, m.b) for m in mine} == {(ada.pk, ada_again.pk), (ada_again.pk, third.pk)}


def test_flagging_adds_new_pairs_updates_open_ones_and_leaves_dismissed_ones(ada, ada_again, clerk):
    assert duplicates.flag_duplicates() == 1
    assert duplicates.flag_duplicates() == 0
    pair = DuplicatePair.objects.get()
    assert (pair.person_a, pair.person_b, pair.similar_name, pair.same_email) == (ada, ada_again, True, False)
    email(ada, "ada@example.org")
    email(ada_again, "ada@example.org")
    duplicates.flag_duplicates(ada)
    pair.refresh_from_db()
    assert pair.same_email and pair.similar_name

    duplicates.dismiss_pair(pair, by=clerk)
    pair.refresh_from_db()
    assert pair.status == DuplicatePair.Status.DISMISSED and pair.decided_by == clerk.user and pair.decided_at
    phone(ada, "555 010 0199")
    phone(ada_again, "5550100199")
    assert duplicates.flag_duplicates() == 0
    pair.refresh_from_db()
    assert pair.status == DuplicatePair.Status.DISMISSED and not pair.same_phone


def test_dismissing_needs_the_permission(ada, ada_again):
    duplicates.flag_duplicates()
    with pytest.raises(PermissionDenied):
        duplicates.dismiss_pair(DuplicatePair.objects.get(), by=staff(make_user("reader", "read_only")))


def test_a_pair_is_stored_once_with_the_lower_key_first(ada, ada_again):
    DuplicatePair.objects.create(person_a=ada, person_b=ada_again)
    for a, b in ((ada, ada_again), (ada_again, ada), (ada, ada)):
        with pytest.raises(IntegrityError), transaction.atomic():
            DuplicatePair.objects.create(person_a=a, person_b=b)


def test_the_nightly_job_and_the_one_person_job_flag_pairs(ada, ada_again):
    tasks.find_duplicates(timestamp=0)  # the scheduler passes the run time
    assert DuplicatePair.objects.count() == 1
    DuplicatePair.objects.all().delete()
    tasks.find_duplicates_of(ada.pk)
    tasks.find_duplicates_of(999_999)  # gone since it was queued: nothing to do
    assert DuplicatePair.objects.count() == 1


# --- merging ---


def test_merging_needs_the_merge_permission(ada, ada_again):
    for subject in (staff(make_user("reader", "read_only")), staff(make_user("nobody"))):
        with pytest.raises(PermissionDenied):
            merge_people(ada, ada_again, by=subject)
    assert Person.objects.count() == 2
    with pytest.raises(ValidationError, match="two different"):
        merge_people(ada, ada, by=staff(make_user("boss", "executive")))


def test_the_survivor_keeps_its_values_fills_blanks_and_takes_what_staff_choose(ada, ada_again, clerk):
    ada.custom = {}
    ada_again.member_number = "2002"
    ada_again.save()
    merge = merge_people(ada, ada_again, by=clerk, take=["member_number"])
    ada.refresh_from_db()
    assert (ada.given_name, ada.middle_name, ada.birth_date, ada.member_number) == ("Ada", "M", D(1980, 5, 1), "2002")
    assert set(merge.taken) == {"middle_name", "birth_date", "member_number"}
    assert merge.merged_by == clerk.user and merge.survivor == ada
    assert not Person.objects.filter(pk=ada_again.pk).exists()
    with pytest.raises(ValueError, match="Not a field"):
        merge_people(ada, Person.objects.create(family_name="X"), by=clerk, take=["uuid"])


def test_child_rows_move_and_one_per_person_flags_stay_with_the_survivor(ada, ada_again, clerk):
    office = Organization.objects.create(name="Harbour Realty")
    employee = RelationshipRole.objects.get(code="employee")
    email(ada, "ada@example.org", preferred=True)
    moved = email(ada_again, "adda@example.org", preferred=True)
    phone(ada_again, "555 0100")
    Relationship.objects.create(person=ada, organization=office, role=employee, is_primary=True)
    other_job = Relationship.objects.create(person=ada_again, organization=office, role=employee, is_primary=True)
    board = Group.objects.create(name="Board", type=GroupType.objects.get(code="board"))
    term = GroupMembership.objects.create(group=board, person=ada_again, position=Position.objects.get(code="member"))

    merge_people(ada, ada_again, by=clerk)

    moved.refresh_from_db()
    other_job.refresh_from_db()
    term.refresh_from_db()
    assert moved.person == ada and not moved.is_preferred
    assert other_job.person == ada and not other_job.is_primary
    assert term.person == ada
    assert ada.email_addresses.count() == 2 and ada.phones.count() == 1 and ada.relationships.count() == 2


def test_contact_points_the_survivor_has_are_dropped_and_listed_on_the_merge(ada, ada_again, clerk):
    kept_email = email(ada, "ada@example.org")
    kept_phone = phone(ada, "(555) 0102")
    work = ContactType.objects.get(kind="phone", code="mobile")
    home = ContactType.objects.get(kind="address", code="mailing")
    kept_address = Address.objects.create(person=ada, type=home, line1="1 Quay  Street", locality="Porton")
    same_email = email(ada_again, "ADA@example.org", preferred=True)
    same_phone = Phone.objects.create(person=ada_again, type=work, number="555-0102", no_calls=True, is_preferred=True)
    Phone.objects.create(person=ada_again, type=work, number="555-0102", extension="7")  # another line: moves
    same_address = Address.objects.create(
        person=ada_again, type=home, line1="1 quay street", locality="PORTON", no_mail=True
    )
    email(ada_again, "twice@example.org")
    email(ada_again, "Twice@example.org")  # listed twice on the merged record alone
    message = Message.objects.create(kind="test", email_address=same_email, to_address="ada@example.org")

    merge = merge_people(ada, ada_again, by=clerk)

    assert sorted(e.email.lower() for e in ada.email_addresses.all()) == ["ada@example.org", "twice@example.org"]
    assert sorted((p.number, p.extension) for p in ada.phones.all()) == [("(555) 0102", ""), ("555-0102", "7")]
    assert list(ada.addresses.all()) == [kept_address]
    for row in (kept_email, kept_phone, kept_address, message):
        row.refresh_from_db()
    assert not kept_email.is_preferred and not kept_phone.is_preferred
    assert kept_phone.no_calls and not kept_phone.no_texts and kept_address.no_mail
    assert message.email_address == kept_email
    assert sorted(d["kind"] for d in merge.dropped) == ["address", "email", "email", "phone"]
    assert {"kind": "phone", "uuid": str(same_phone.uuid), "kept": str(kept_phone.uuid)} in merge.dropped
    assert str(same_address.uuid) in {d["uuid"] for d in merge.dropped}


def test_a_login_moves_to_a_survivor_without_one_and_two_logins_refuse(ada, ada_again, clerk):
    ada_again.account = make_user("adda")
    ada_again.save()
    merge = merge_people(ada, ada_again, by=clerk)
    ada.refresh_from_db()
    assert ada.account.email == "adda@example.org" and "account" in merge.taken

    third = Person.objects.create(given_name="Ada", family_name="Quill", account=make_user("ada2"))
    with pytest.raises(ValidationError, match="login"):
        merge_people(ada, third, by=clerk)


def test_overlapping_terms_in_the_same_position_refuse_the_merge_and_nothing_changes(ada, ada_again, clerk):
    board = Group.objects.create(name="Board", type=GroupType.objects.get(code="board"))
    chair = Position.objects.get(code="chair")
    GroupMembership.objects.create(group=board, person=ada, position=chair, start_date=D(2026, 1, 1))
    GroupMembership.objects.create(
        group=board, person=ada_again, position=chair, start_date=D(2025, 1, 1), end_date=D(2026, 1, 1)
    )
    email(ada_again, "adda@example.org")
    with pytest.raises(ValidationError, match="same days"):
        merge_people(ada, ada_again, by=clerk)
    assert Person.objects.count() == 2 and ada_again.email_addresses.count() == 1
    # Back-to-back terms do not clash.
    GroupMembership.objects.filter(person=ada_again).update(end_date=D(2025, 12, 31))
    merge_people(ada, ada_again, by=clerk)
    assert ada.group_memberships.count() == 2


def test_the_merged_uuid_redirects_even_after_the_survivor_is_merged_in_turn(ada, ada_again, clerk):
    first_uuid = ada_again.uuid
    merge_people(ada, ada_again, by=clerk)
    assert resolve_person(first_uuid) == ada and resolve_person(str(ada.uuid)) == ada
    third = Person.objects.create(given_name="Ada", family_name="Quill-Byrne")
    merge_people(third, ada, by=clerk)
    assert resolve_person(first_uuid) == third and resolve_person(ada.uuid) == third
    assert PersonMerge.objects.filter(survivor=third).count() == 2
    assert resolve_person("not a uuid") is None and resolve_person("00000000-0000-0000-0000-000000000000") is None


def test_both_histories_stay_readable_on_the_survivor(ada, ada_again, clerk):
    ada_again.preferred_name = "Addie"
    ada_again.save()
    merge_people(ada, ada_again, by=clerk)
    events = list(history_of(ada))
    merged_events = [e for e in events if e.pgh_obj_id == str(ada_again.pk)]
    assert [e.pgh_label for e in merged_events] == ["delete", "update", "insert"]
    assert merged_events[0].pgh_context["merge_into"] == ada.pk
    assert any(e.pgh_obj_id == str(ada.pk) and e.pgh_label == "update" for e in events)


def test_the_merge_deletes_the_merged_persons_pairs_and_sends_a_signal(ada, ada_again, clerk):
    other = Person.objects.create(given_name="Ada", family_name="Quill")
    duplicates.flag_duplicates()
    assert DuplicatePair.objects.count() == 3
    heard = []

    def listener(sender, survivor, merge, merged_pk, **kwargs):
        heard.append((survivor, merge.merged_uuid, merged_pk))

    person_merged.connect(listener)
    try:
        merge_people(ada, ada_again, by=clerk)
    finally:
        person_merged.disconnect(listener)
    assert heard == [(ada, ada_again.uuid, ada_again.pk)]
    assert list(DuplicatePair.objects.values_list("person_a", "person_b")) == [(ada.pk, other.pk)]


# --- catalogue and roles ---


@pytest.mark.parametrize(
    ("source", "path"),
    [(key, path) for key in ("duplicate_pairs", "person_merges") for path in reporting.catalogue.paths(key, depth=1)],
)
def test_every_duplicate_and_merge_field_works(source, path, ada, ada_again, clerk):
    duplicates.flag_duplicates()
    merge_people(ada, Person.objects.create(given_name="Ada", family_name="Quil"), by=clerk)
    check_field(reporting.catalogue, source, path)


def test_starter_roles_hold_the_merge_permissions():
    def codenames(role: str) -> set[str]:
        return set(Role.objects.get(role__starter=role).permissions.values_list("codename", flat=True))

    assert {"merge_person", "view_duplicatepair", "change_duplicatepair", "view_personmerge"} <= codenames("membership")
    assert "merge_person" in codenames("executive")
    assert "view_duplicatepair" in codenames("read_only") and "merge_person" not in codenames("read_only")
