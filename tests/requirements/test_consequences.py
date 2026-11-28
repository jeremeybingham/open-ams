# SPDX-License-Identifier: AGPL-3.0-or-later
"""Reminders, sanction batches and the reinstatement suggestion (#75, D-0041, D-0168). Names and courses are
invented."""

import datetime
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.urls import reverse

from open_ams import attention, reporting
from open_ams.memberships import batches, lifecycle
from open_ams.memberships.models import Membership, MembershipBatch, MoveSource
from open_ams.memberships.models import Status as S
from open_ams.notifications.models import Message
from open_ams.people.merge import merge_people
from open_ams.people.models import ContactType, EmailAddress, Organization, Person
from open_ams.permissions import SYNC_SUBJECT, staff
from open_ams.reporting.checks import check_field
from open_ams.requirements import consequences, engine, tasks
from open_ams.requirements.models import (
    Credential,
    CredentialType,
    Reminder,
    RequirementExemption,
    RequirementRule,
    RequirementState,
    Sanction,
    SanctionAction,
)
from tests.memberships.test_memberships import login, make_user
from tests.requirements.test_rules import Clock, course, join, make_rule

pytestmark = pytest.mark.django_db

D = datetime.date
DEADLINE = D(2026, 12, 31)


@pytest.fixture(autouse=True)
def clock(monkeypatch) -> Clock:
    """'Today' for the engine (signals recalculate on it) and for the lifecycle service (confirmed moves)."""
    found = Clock()
    monkeypatch.setattr(engine, "association_today", lambda: found.day)
    monkeypatch.setattr(lifecycle, "association_today", lambda: found.day)
    return found


def with_email(person: Person, email: str) -> Person:
    EmailAddress.objects.create(person=person, email=email, type=ContactType.objects.get(kind="email", code="home"))
    return person


@pytest.fixture
def ada() -> Person:
    return with_email(Person.objects.create(given_name="Ada", family_name="Quill", member_number="1001"), "ada@x.org")


@pytest.fixture
def ben() -> Person:
    return with_email(Person.objects.create(given_name="Ben", family_name="Marsh", member_number="1002"), "ben@x.org")


def night(clock: Clock, day: datetime.date) -> dict[str, int]:
    """The nightly job on ``day``."""
    clock.day = day
    engine.recalculate_all(day)
    return consequences.run(day)


def reminders(person) -> list[tuple]:
    return list(Reminder.objects.filter(person=person).order_by("pk").values_list("due_on", "offset"))


def sanctioned(rule) -> list[tuple]:
    return list(Sanction.objects.filter(rule=rule).order_by("pk").values_list("person_id", "action", "sanction_on"))


# --- the reminder schedule ---


@pytest.mark.parametrize(
    ("on", "expected"),
    [
        (D(2026, 10, 1), None),  # 91 days before
        (D(2026, 10, 2), -90),
        (D(2026, 11, 1), -60),  # 60 days before
        (D(2026, 12, 10), -30),  # a missed night: the latest reminder day that has come
        (D(2026, 12, 31), -30),
        (D(2027, 1, 1), 1),
        (D(2027, 1, 29), 1),
        (D(2027, 1, 30), 30),
        (D(2027, 6, 1), 30),
    ],
)
def test_the_reminder_due_is_the_latest_day_that_has_come(on, expected):
    assert consequences.reminder_offset(DEADLINE, on, [90, 60, 30], [1, 30]) == expected


def test_a_rule_starts_with_the_default_schedule_and_checks_the_sanction_days(regular, ce):
    rule = make_rule([regular], kinds=[ce])
    assert (rule.reminders_before, rule.reminders_after) == ([90, 60, 30], [1, 30])
    assert rule.suspend_after_days is None and rule.terminate_after_days is None
    rule.suspend_after_days, rule.terminate_after_days = 30, 30
    with pytest.raises(ValidationError) as caught:
        rule.full_clean()
    assert "terminate_after_days" in caught.value.message_dict


# --- requirement reminders ---


def test_a_due_requirement_is_reminded_once_per_reminder_day(here, regular, ce, ada, clock):
    rule = make_rule([regular], kinds=[ce])
    join(regular, ada)
    night(clock, D(2026, 10, 1))
    assert reminders(ada) == []
    night(clock, D(2026, 10, 2))
    night(clock, D(2026, 10, 3))
    assert reminders(ada) == [(DEADLINE, -90)]
    night(clock, D(2026, 12, 5))  # the 60-day night was missed: only the 30-day reminder goes
    assert reminders(ada) == [(DEADLINE, -90), (DEADLINE, -30)]
    message = Message.objects.filter(person=ada, kind="requirements.reminder").latest("pk")
    assert message.merge_data == {"requirement": rule.label, "deadline": "2026-12-31", "days": 30, "overdue": False}
    assert "Continuing education" in message.subject and "30 days" in message.subject
    assert "2026-12-31" in message.text_body and "Quill" not in message.text_body


def test_an_overdue_requirement_is_reminded_after_the_deadline(here, regular, ce, ada, clock):
    make_rule([regular], kinds=[ce], reminders_before=[])
    join(regular, ada)
    night(clock, D(2027, 1, 1))
    night(clock, D(2027, 1, 30))
    assert reminders(ada) == [(DEADLINE, 1), (DEADLINE, 30)]
    message = Message.objects.filter(person=ada).latest("pk")
    assert message.merge_data["overdue"] is True and "Overdue" in message.subject


def test_met_and_exempt_requirements_are_not_reminded(here, regular, ce, ada, ben, clock):
    rule = make_rule([regular], kinds=[ce], hours=Decimal(3))
    join(regular, ada)
    join(regular, ben)
    course(ada, ce, D(2026, 3, 1))
    RequirementExemption.objects.create(person=ben, rule=rule, reason="Medical leave", starts_on=D(2026, 1, 1))
    night(clock, D(2026, 12, 1))
    assert reminders(ada) == reminders(ben) == []


def test_someone_without_an_email_address_gets_a_reminder_record_without_a_message(here, regular, ce, clock):
    make_rule([regular], kinds=[ce])
    cy = Person.objects.create(given_name="Cy", family_name="Wren")
    join(regular, cy)
    counts = night(clock, D(2026, 12, 1))
    assert reminders(cy) == [(DEADLINE, -30)] and Reminder.objects.get().message is None
    assert counts["reminders_not_sent"] == 1 and not Message.objects.exists()


def test_a_rule_with_no_reminder_days_sends_none(here, regular, ce, ada, clock):
    make_rule([regular], kinds=[ce], reminders_before=[], reminders_after=[])
    join(regular, ada)
    night(clock, D(2026, 12, 1))
    night(clock, D(2027, 2, 1))
    assert reminders(ada) == []


# --- credential reminders ---


@pytest.fixture
def license_type() -> CredentialType:
    return CredentialType.objects.create(code="re_license", label="Real estate license", reminders_after=[7])


def licence(person, type_, expires, **fields) -> Credential:
    return Credential.objects.create(person=person, type=type_, number="SL100", expires_on=expires, **fields)


def test_a_credential_is_reminded_before_and_after_it_expires(here, regular, ada, license_type, clock):
    assert CredentialType(code="x", label="X").reminders_before == [90, 60, 30]
    join(regular, ada)
    held = licence(ada, license_type, D(2026, 8, 31))
    night(clock, D(2026, 7, 2))
    assert reminders(ada) == [(D(2026, 8, 31), -60)]
    message = Message.objects.get(person=ada)
    assert message.kind == "requirements.credential_reminder"
    assert message.merge_data == {"credential": "Real estate license", "expires_on": "2026-08-31", "days": 60,
                                  "expired": False}  # fmt: skip
    assert "SL100" not in message.text_body
    night(clock, D(2026, 9, 7))
    assert reminders(ada)[-1] == (D(2026, 8, 31), 7)
    held.expires_on = D(2028, 8, 31)  # renewed on the same record: a new expiry, a new schedule
    held.save()
    night(clock, D(2026, 9, 8))
    assert len(reminders(ada)) == 2


def test_no_credential_reminder_without_a_current_membership_or_after_a_renewal(
    here, regular, ada, ben, license_type, clock
):
    licence(ada, license_type, D(2026, 8, 31))  # no membership
    join(regular, ben)
    licence(ben, license_type, D(2026, 8, 31))
    licence(ben, license_type, D(2028, 8, 31))  # renewed as a new record
    licence(ben, CredentialType.objects.create(code="gri", label="GRI", reminders_before=[]), D(2026, 8, 31))
    night(clock, D(2026, 8, 1))
    assert reminders(ada) == reminders(ben) == []


# --- sanctions ---


def overdue_rule(types, **fields) -> RequirementRule:
    values = {"kinds": [types[1]], "suspend_after_days": 31, "terminate_after_days": 59, "reminders_after": []}
    return make_rule([types[0]], **(values | fields))


def test_a_suspension_batch_is_prepared_on_its_day_and_only_once(here, regular, ce, ada, ben, clock):
    rule = overdue_rule((regular, ce))
    mine = join(regular, ada)
    join(regular, ben)
    course(ben, ce, D(2026, 3, 1), hours="12")
    night(clock, D(2027, 1, 30))
    assert not Sanction.objects.exists()
    counts = night(clock, D(2027, 1, 31))
    assert counts["batches"] == 1
    assert sanctioned(rule) == [(ada.pk, SanctionAction.SUSPEND, D(2027, 1, 31))]
    batch = MembershipBatch.objects.get()
    assert (batch.to_status, batch.source, batch.effective_on, batch.reason.code) == (
        S.SUSPENDED, MoveSource.JOB, D(2027, 1, 31), "requirement_not_met",
    )  # fmt: skip
    assert batch.state == MembershipBatch.State.PREPARED and "Quill" not in batch.title
    assert list(batch.items.values_list("membership", flat=True)) == [mine.pk]
    night(clock, D(2027, 2, 1))
    assert MembershipBatch.objects.count() == 1
    mine.refresh_from_db()
    assert mine.status == S.ACTIVE  # nothing moves until staff confirm
    night(clock, D(2027, 2, 28))
    assert sanctioned(rule)[-1] == (ada.pk, SanctionAction.TERMINATE, D(2027, 2, 28))
    assert MembershipBatch.objects.filter(to_status=S.TERMINATED).count() == 1


def test_a_cycle_found_overdue_past_its_termination_day_is_not_suspended_first(here, regular, ce, ada, clock):
    rule = overdue_rule((regular, ce))
    join(regular, ada)
    night(clock, D(2027, 3, 15))
    assert sanctioned(rule) == [(ada.pk, SanctionAction.TERMINATE, D(2027, 2, 28))]


def test_only_memberships_the_rule_applies_to_with_this_association_are_sanctioned(
    here, regular, emeritus, ce, ada, clock
):
    overdue_rule((regular, ce))
    mine = join(regular, ada)
    join(emeritus, ada)
    elsewhere = Organization.objects.create(name="Hilltop Association", kind=Organization.Kind.ASSOCIATION)
    join(regular, ada, association=elsewhere)
    night(clock, D(2027, 1, 31))
    assert list(MembershipBatchItems()) == [mine.pk]


def MembershipBatchItems():
    return MembershipBatch.objects.get().items.values_list("membership", flat=True)


def test_no_sanction_without_sanction_days(here, regular, ce, ada, clock):
    make_rule([regular], kinds=[ce])
    join(regular, ada)
    night(clock, D(2027, 6, 1))
    assert not Sanction.objects.exists() and not MembershipBatch.objects.exists()


def test_a_person_with_nothing_left_to_move_is_recorded_without_a_batch(here, regular, ce, ada, clock):
    rule = overdue_rule((regular, ce), terminate_after_days=None)
    membership = join(regular, ada)
    clock.day = D(2027, 1, 20)
    lifecycle.move(membership, S.SUSPENDED, reason="sanction", by=make_user("boss"), source=MoveSource.STAFF)
    night(clock, D(2027, 1, 31))
    assert sanctioned(rule) == [(ada.pk, SanctionAction.SUSPEND, D(2027, 1, 31))]
    assert Sanction.objects.get().batch is None and not MembershipBatch.objects.exists()


def test_meeting_the_requirement_takes_the_person_out_of_a_waiting_batch(here, regular, ce, ada, clock):
    overdue_rule((regular, ce))
    join(regular, ada)
    night(clock, D(2027, 1, 31))
    item = MembershipBatch.objects.get().items.get()
    assert item.included
    clock.day = D(2027, 2, 3)
    course(ada, ce, D(2027, 2, 2), hours="12")  # late evidence clears the overdue cycle
    item.refresh_from_db()
    assert not item.included


# --- reinstatement ---


def suggestions(subject=SYNC_SUBJECT) -> list:
    return [r for r in attention.queue(subject)[0] if r.kind == "reinstatement_suggested"]


def test_reinstatement_is_suggested_once_a_suspended_member_meets_the_requirement(here, regular, ce, ada, clock):
    overdue_rule((regular, ce), terminate_after_days=None)
    membership = join(regular, ada)
    night(clock, D(2027, 1, 31))
    boss = make_user("boss", "executive")
    batches.confirm_batch(MembershipBatch.objects.get(), by=boss)
    membership.refresh_from_db()
    assert membership.status == S.SUSPENDED
    assert suggestions() == []  # still overdue
    clock.day = D(2027, 2, 10)
    course(ada, ce, D(2027, 2, 9), hours="12")
    rows = suggestions()
    assert len(rows) == 1 and "Quill" not in rows[0].item.title and str(ada.pk) in rows[0].item.title
    assert rows[0].item.url == reverse("open_ams_memberships:status", args=[membership.pk])
    assert suggestions(staff(make_user("clerk", "membership")))
    assert suggestions(staff(make_user("reader", "read_only"))) == []
    lifecycle.move(membership, S.ACTIVE, reason="reinstated", by=boss)
    assert suggestions() == []


def test_no_reinstatement_while_another_requirement_is_overdue(here, regular, ce, ada, clock):
    overdue_rule((regular, ce), terminate_after_days=None)
    make_rule([regular], code="ethics", label="Ethics", rule_type="course", hours=None, kinds=[ce],
              cycle_starts_on=D(2026, 1, 1), reminders_after=[])  # fmt: skip
    join(regular, ada)
    night(clock, D(2027, 1, 31))
    batches.confirm_batch(MembershipBatch.objects.get(), by=make_user("boss", "executive"))
    clock.day = D(2027, 2, 2)
    course(ada, ce, D(2027, 2, 1), hours="12")
    assert RequirementRule.objects.get(code="ethics").statuses.get(cycle_start=D(2026, 1, 1)).state == (
        RequirementState.MET
    )  # one course meets both: no suggestion is hidden by the second rule
    assert len(suggestions()) == 1


# --- the nightly job, merges, the catalogue and the screens ---


def test_the_nightly_job_works_out_statuses_then_consequences(here, regular, ce, ada, clock, monkeypatch):
    make_rule([regular], kinds=[ce])
    join(regular, ada)
    clock.day = D(2026, 12, 1)
    monkeypatch.setattr(tasks, "association_today", lambda: clock.day)
    tasks.recalculate_all(timestamp=0)  # the scheduler passes the run time
    assert reminders(ada) == [(DEADLINE, -30)]


def test_a_merge_keeps_one_reminder_and_one_sanction(here, regular, ce, ada, clock):
    rule = overdue_rule((regular, ce), terminate_after_days=None, reminders_after=[1])
    twin = Person.objects.create(given_name="Ada", family_name="Quill")
    join(regular, ada)
    join(regular, twin)
    night(clock, D(2027, 1, 31))
    assert Reminder.objects.count() == 2 and Sanction.objects.count() == 2
    merge_people(ada, twin, by=staff(make_user("boss", "executive")))
    assert reminders(ada) == [(DEADLINE, 1)] and sanctioned(rule) == [(ada.pk, "suspend", D(2027, 1, 31))]


SOURCES = ("requirement_reminders", "requirement_sanctions")


def every_path():
    return [(key, path) for key in SOURCES for path in reporting.catalogue.paths(key, depth=1)]


@pytest.mark.parametrize(("source", "path"), every_path())
def test_every_consequences_field_filters_groups_sums_and_exports(source, path, here, regular, ce, ada, clock):
    overdue_rule((regular, ce))
    join(regular, ada)
    night(clock, D(2027, 1, 31))
    check_field(reporting.catalogue, source, path)


def test_the_relations_from_people_and_rules(here, regular, ce, ada, clock):
    overdue_rule((regular, ce))
    join(regular, ada)
    night(clock, D(2027, 1, 31))
    check_field(reporting.catalogue, "people", "reminders.offset")
    check_field(reporting.catalogue, "people", "sanctions.action")
    check_field(reporting.catalogue, "requirement_rules", "sanctions.batch_state")


def test_staff_set_the_reminder_schedule_and_sanction_days(client, regular, ce):
    login(client, "membership")
    url = reverse("requirement_rules:add")
    page = client.get(url)
    assert "90,60,30" in page.text and "terminate_after_days" in page.text
    data = {
        "label": "Ethics course", "code": "ethics", "description": "", "order": "0", "active": "on",
        "rule_type": "course", "hours": "", "region": "", "valid_months": "", "credential_type": "",
        "cycle_kind": "fixed", "cycle_months": "36", "cycle_starts_on": "2026-01-01", "new_member_days": "",
        "window_counts_for_next_cycle": "on", "membership_types": [regular.pk], "evidence_kinds": [ce.pk],
        "reminders_before": "60,14", "reminders_after": "", "suspend_after_days": "31", "terminate_after_days": "59",
    }  # fmt: skip
    assert client.post(url, data).status_code == 302
    made = RequirementRule.objects.get()
    assert (made.reminders_before, made.reminders_after, made.suspend_after_days) == ([60, 14], [], 31)
    types = client.get(reverse("credential_types:add"))
    assert "reminders_before" in types.text


def test_membership_counts_are_unchanged_by_a_cancelled_batch(here, regular, ce, ada, clock):
    """Cancelling a prepared batch is final: the person is not prepared again the next night."""
    overdue_rule((regular, ce), terminate_after_days=None)
    join(regular, ada)
    night(clock, D(2027, 1, 31))
    batches.cancel_batch(MembershipBatch.objects.get(), by=make_user("boss", "executive"))
    night(clock, D(2027, 2, 1))
    assert MembershipBatch.objects.count() == 1 and Membership.objects.get().status == S.ACTIVE
