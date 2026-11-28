# SPDX-License-Identifier: AGPL-3.0-or-later
"""open_ams.memberships lifecycle: the allowed moves, the one move service, moves dated ahead and the daily job, the
grace job, batches staff confirm, layer status codes, status labels, catalogue, field policy and the staff screens
(D-0036, D-0037, D-0041). Names are invented."""

import datetime

import pytest
from django.core.exceptions import ValidationError
from django.test import override_settings
from django.urls import reverse

from open_ams import history, permissions, reporting
from open_ams.memberships import batches, lifecycle, registry
from open_ams.memberships.lifecycle import ALLOWED, MoveNotAllowed, apply_due, cancel, lapse_after_grace, move
from open_ams.memberships.models import (
    Membership,
    MembershipBatch,
    MembershipTerm,
    MembershipType,
    MoveSource,
    Status,
    StatusChange,
    StatusLabel,
    StatusReason,
    status_labels,
)
from open_ams.memberships.signals import status_changed
from open_ams.memberships.terms import grant_term
from open_ams.people.models import Organization, Person
from open_ams.permissions import member, staff
from open_ams.reporting.checks import check_field
from tests.memberships.test_memberships import join, login, make_user

pytestmark = pytest.mark.django_db

D = datetime.date
S = Status
TODAY = D(2026, 6, 10)


@pytest.fixture
def here() -> Organization:
    association = Organization.objects.create(name="Riverbend Area Association", kind=Organization.Kind.ASSOCIATION)
    with override_settings(ASSOCIATION_UUID=association.uuid, ASSOCIATION_TIME_ZONE="UTC"):
        yield association


@pytest.fixture
def ada() -> Person:
    return Person.objects.create(given_name="Ada", family_name="Quill")


@pytest.fixture
def ben() -> Person:
    return Person.objects.create(given_name="Ben", family_name="Orchard")


@pytest.fixture
def regular() -> MembershipType:
    return MembershipType.objects.create(code="regular", label="Regular", grace_days=30)


@pytest.fixture
def clerk():
    return make_user("clerk", "membership")


def joined(mtype, holder, status=S.ACTIVE) -> Membership:
    return join(mtype, holder, joined=D(2025, 1, 1), status=status)


# --- the table and the move service ---


def test_the_table_covers_every_state_and_only_known_ones():
    assert set(ALLOWED) == set(Status.values)
    for targets in ALLOWED.values():
        assert targets <= set(Status.values)
    assert ALLOWED[S.DECEASED] == frozenset()
    assert {S.ACTIVE} <= ALLOWED[S.SUSPENDED] & ALLOWED[S.LAPSED] & ALLOWED[S.TERMINATED]
    assert all(state not in targets for state, targets in ALLOWED.items())


def test_a_move_applies_at_once_writes_a_row_and_ends_the_membership(here, ada, regular):
    membership = joined(regular, ada)
    change = move(membership, S.RESIGNED, reason="member_request", effective_on=D(2026, 6, 1), today=TODAY)
    membership.refresh_from_db()
    assert membership.status == S.RESIGNED and membership.ended_on == D(2026, 6, 1)
    assert change.state == StatusChange.State.APPLIED and change.applied_at is not None
    assert (change.from_status, change.to_status, change.reason.code) == (S.ACTIVE, S.RESIGNED, "member_request")
    assert change.source == MoveSource.STAFF


def test_a_reinstatement_clears_the_end_date(here, ada, regular, clerk):
    membership = joined(regular, ada)
    move(membership, S.TERMINATED, reason="non_payment", effective_on=D(2026, 3, 1), by=clerk, today=TODAY)
    back = move(membership, S.ACTIVE, reason="reinstated", effective_on=D(2026, 6, 1), by=clerk, today=TODAY)
    membership.refresh_from_db()
    assert membership.status == S.ACTIVE and membership.ended_on is None
    assert back.is_reinstatement and back.effective_on == D(2026, 6, 1) and back.created_by == clerk


def test_a_move_outside_the_table_is_refused_and_writes_nothing(here, ada, regular):
    membership = joined(regular, ada)
    with pytest.raises(MoveNotAllowed):
        move(membership, S.APPLIED, reason="correction", today=TODAY)
    move(membership, S.DECEASED, reason="deceased", today=TODAY)
    with pytest.raises(MoveNotAllowed):
        move(membership, S.ACTIVE, reason="correction", today=TODAY)
    assert StatusChange.objects.count() == 1


def test_a_move_before_the_join_date_or_with_an_unknown_reason_is_refused(here, ada, regular):
    membership = joined(regular, ada)
    with pytest.raises(ValidationError):
        move(membership, S.RESIGNED, reason="member_request", effective_on=D(2024, 12, 31), today=TODAY)
    with pytest.raises(ValidationError):
        move(membership, S.RESIGNED, reason="no_such_reason", today=TODAY)


@pytest.mark.parametrize("to", [S.SUSPENDED, S.TERMINATED])
def test_suspension_and_termination_need_a_person(here, ada, regular, clerk, to):
    membership = joined(regular, ada)
    for source in (MoveSource.JOB, MoveSource.IMPORT, MoveSource.LAYER):
        with pytest.raises(MoveNotAllowed):
            move(membership, to, reason="sanction", source=source, today=TODAY)
    with pytest.raises(MoveNotAllowed):
        move(membership, to, reason="sanction", source=MoveSource.STAFF, by=None, today=TODAY)
    prepared = MembershipBatch.objects.create(
        title="t", to_status=to, reason=StatusReason.objects.get(code="sanction"), effective_on=TODAY
    )
    with pytest.raises(MoveNotAllowed):
        move(membership, to, reason="sanction", source=MoveSource.BATCH, batch=prepared, today=TODAY)
    move(membership, to, reason="sanction", source=MoveSource.STAFF, by=clerk, today=TODAY)
    membership.refresh_from_db()
    assert membership.status == to


def test_every_applied_move_sends_the_signal(here, ada, regular):
    membership = joined(regular, ada)
    heard = []

    def receiver(sender, membership, change, **kwargs):
        heard.append((membership.status, change.to_status))

    status_changed.connect(receiver)
    try:
        move(membership, S.RESIGNED, reason="member_request", effective_on=D(2026, 7, 1), today=TODAY)
        assert heard == []  # scheduled, not applied
        apply_due(today=D(2026, 7, 1))
    finally:
        status_changed.disconnect(receiver)
    assert heard == [(S.RESIGNED, S.RESIGNED)]


def test_moves_are_kept_in_the_change_history(here, ada, regular):
    membership = joined(regular, ada)
    change = move(membership, S.RESIGNED, reason="member_request", today=TODAY)
    assert history.events_for(change)
    assert any((e.pgh_context or {}).get("status_change") == change.pk
               for e in history.events_for(membership))  # fmt: skip


# --- dated ahead ---


def test_a_move_dated_ahead_waits_for_the_daily_job(here, ada, regular):
    membership = joined(regular, ada)
    change = move(membership, S.RESIGNED, reason="member_request", effective_on=D(2026, 7, 1), today=TODAY)
    membership.refresh_from_db()
    assert change.state == StatusChange.State.SCHEDULED and membership.status == S.ACTIVE
    assert apply_due(today=D(2026, 6, 30)) == {"applied": 0, "cancelled": 0}
    assert apply_due(today=D(2026, 7, 1)) == {"applied": 1, "cancelled": 0}
    membership.refresh_from_db()
    change.refresh_from_db()
    assert membership.status == S.RESIGNED and membership.ended_on == D(2026, 7, 1)
    assert change.state == StatusChange.State.APPLIED


def test_a_scheduled_move_no_longer_allowed_is_cancelled_with_the_reason(here, ada, regular):
    membership = joined(regular, ada)
    later = move(membership, S.RESIGNED, reason="member_request", effective_on=D(2026, 7, 1), today=TODAY)
    move(membership, S.DECEASED, reason="deceased", today=TODAY)
    assert apply_due(today=D(2026, 7, 1)) == {"applied": 0, "cancelled": 1}
    later.refresh_from_db()
    assert later.state == StatusChange.State.CANCELLED and later.cancel_note


def test_a_scheduled_move_records_the_status_it_actually_left(here, ada, regular, clerk):
    membership = joined(regular, ada)
    later = move(membership, S.RESIGNED, reason="member_request", effective_on=D(2026, 7, 1), today=TODAY)
    move(membership, S.SUSPENDED, reason="sanction", by=clerk, today=TODAY)
    apply_due(today=D(2026, 7, 1))
    later.refresh_from_db()
    assert (later.from_status, later.state) == (S.SUSPENDED, StatusChange.State.APPLIED)


def test_staff_cancel_a_scheduled_move_only(here, ada, regular):
    membership = joined(regular, ada)
    later = move(membership, S.RESIGNED, reason="member_request", effective_on=D(2026, 7, 1), today=TODAY)
    cancel(later, note="Changed their mind.")
    assert apply_due(today=D(2026, 7, 1))["applied"] == 0
    with pytest.raises(ValidationError):
        cancel(later)


def test_the_daily_job_is_scheduled():
    from open_ams.memberships import tasks

    assert tasks.apply_status_moves.name == "open_ams.memberships.apply_status_moves"


# --- the grace job ---


def test_the_grace_job_lapses_memberships_after_grace_only(here, ada, ben, regular):
    over = join(regular, ada, joined=D(2025, 1, 1))
    grant_term(over, MembershipTerm.Granted.JOIN)  # to 2025-12-31; grace to 2026-01-30
    in_grace = join(regular, ben, joined=D(2025, 1, 1))
    MembershipTerm.objects.create(
        membership=in_grace, start_date=D(2025, 1, 1), end_date=D(2026, 5, 31), granted="staff"
    )
    assert lapse_after_grace(today=D(2026, 1, 30)) == 0
    assert lapse_after_grace(today=TODAY) == 1
    over.refresh_from_db()
    in_grace.refresh_from_db()
    assert over.status == S.LAPSED and over.ended_on == D(2026, 1, 31)
    assert in_grace.status == S.ACTIVE and in_grace.renewal_due(TODAY)
    change = over.status_changes.get()
    assert (change.source, change.reason.code, change.effective_on) == (MoveSource.JOB, "grace_ended", D(2026, 1, 31))
    assert lapse_after_grace(today=TODAY) == 0


def test_the_grace_job_leaves_memberships_with_a_scheduled_move(here, ada, regular):
    membership = join(regular, ada, joined=D(2025, 1, 1))
    grant_term(membership, MembershipTerm.Granted.JOIN)
    move(membership, S.RESIGNED, reason="member_request", effective_on=D(2026, 7, 1), today=TODAY)
    assert lapse_after_grace(today=TODAY) == 0


def test_the_grace_job_leaves_suspended_and_termless_memberships(here, ada, ben, regular, clerk):
    suspended = join(regular, ada, joined=D(2025, 1, 1))
    grant_term(suspended, MembershipTerm.Granted.JOIN)
    move(suspended, S.SUSPENDED, reason="sanction", by=clerk, today=D(2025, 6, 1))
    joined(regular, ben)  # no terms
    assert lapse_after_grace(today=TODAY) == 0


# --- batches ---


def _batch(memberships, to=S.SUSPENDED, effective_on=TODAY):
    return batches.prepare_batch(
        title="Suspend: CE not complete",
        to_status=to,
        reason="requirement_not_met",
        effective_on=effective_on,
        memberships=memberships,
        source=MoveSource.JOB,
    )


def test_a_batch_takes_only_memberships_that_may_move(here, ada, ben, regular):
    active, ended = joined(regular, ada), joined(regular, ben, status=S.RESIGNED)
    batch = _batch([active, ended])
    assert list(batch.items.values_list("membership", flat=True)) == [active.pk]
    assert batch.state == MembershipBatch.State.PREPARED
    active.refresh_from_db()
    assert active.status == S.ACTIVE  # nothing happens before confirming


def test_confirming_a_batch_moves_the_included_and_records_each(here, ada, ben, regular, clerk):
    a, b = joined(regular, ada), joined(regular, ben)
    c = joined(regular, Person.objects.create(given_name="Cy", family_name="Fenn"))
    batch = _batch([a, b, c])
    batch.items.filter(membership=b).update(included=False)
    move(c, S.DECEASED, reason="deceased", today=TODAY)  # no longer able to move
    counts = batches.confirm_batch(batch, by=clerk)
    assert counts == {"moved": 1, "skipped": 1, "left_out": 1}
    for m in (a, b, c):
        m.refresh_from_db()
    assert (a.status, b.status, c.status) == (S.SUSPENDED, S.ACTIVE, S.DECEASED)
    item_a, item_c = batch.items.get(membership=a), batch.items.get(membership=c)
    assert (
        item_a.change.batch == batch and item_a.change.source == MoveSource.BATCH and item_a.change.created_by == clerk
    )
    assert item_c.change is None and item_c.skipped
    batch.refresh_from_db()
    assert (batch.state, batch.decided_by) == (MembershipBatch.State.CONFIRMED, clerk)


def test_a_batch_dated_ahead_schedules_its_moves(here, ada, regular, clerk):
    membership = joined(regular, ada)
    batch = _batch([membership], effective_on=D(2099, 1, 1))
    batches.confirm_batch(batch, by=clerk)
    membership.refresh_from_db()
    assert membership.status == S.ACTIVE
    assert batch.changes.get().state == StatusChange.State.SCHEDULED
    assert apply_due(today=D(2099, 1, 1))["applied"] == 1
    membership.refresh_from_db()
    assert membership.status == S.SUSPENDED


def test_a_batch_is_decided_once_and_by_a_person(here, ada, regular, clerk):
    batch = _batch([joined(regular, ada)])
    with pytest.raises(ValidationError):
        batches.confirm_batch(batch, by=None)
    batches.cancel_batch(batch, by=clerk)
    with pytest.raises(ValidationError):
        batches.confirm_batch(batch, by=clerk)
    assert not StatusChange.objects.exists()


# --- layer codes and labels ---


def test_a_layer_maps_its_codes_onto_the_core_states():
    codes = registry.StatusCodes(
        "test_m1", "Test", {"A": ("active",), "P": ("provisional",), "I": ("lapsed", "terminated")}
    )
    registry.register_status_codes(codes)
    try:
        assert registry.status_code("test_m1", "terminated") == "I"
        assert registry.status_code("test_m1", "applied") is None
        assert registry.statuses_for("test_m1", "I") == ("lapsed", "terminated")
        with pytest.raises(ValueError):
            registry.register_status_codes(codes)
    finally:
        registry.unregister(status_codes=["test_m1"])
    with pytest.raises(ValueError):
        registry.StatusCodes("x", "X", {"A": ("active",), "B": ("active",)})
    with pytest.raises(ValueError):
        registry.register_status_codes(registry.StatusCodes("x", "X", {"A": ("dormant",)}))


def test_staff_rename_a_status_label(here):
    assert status_labels()["lapsed"] == "Lapsed"
    StatusLabel.objects.filter(status="lapsed").update(label="Expired")
    assert status_labels()["lapsed"] == "Expired"
    assert StatusLabel.objects.count() == len(Status.values)


# --- catalogue and field policy ---


@pytest.mark.parametrize(
    ("source", "path"),
    [
        (k, p)
        for k in ("membership_status_changes", "membership_batches")
        for p in reporting.catalogue.paths(k, depth=1)
    ],
)
def test_every_lifecycle_field_filters_groups_and_exports(source, path, here, ada, regular, clerk):
    membership = joined(regular, ada)
    batches.confirm_batch(_batch([membership]), by=clerk)
    check_field(reporting.catalogue, source, path)


def test_members_see_their_own_moves_but_not_the_reason(here, ada, ben, regular):
    account = make_user("ada")
    ada.account = account
    ada.save()
    mine, theirs = joined(regular, ada), joined(regular, ben)
    move(mine, S.RESIGNED, reason="member_request", today=TODAY)
    move(theirs, S.RESIGNED, reason="member_request", today=TODAY)
    subject = member(account)
    seen = permissions.scoped(subject, "membership_status_changes", StatusChange.objects.all())
    assert list(seen.values_list("membership", flat=True)) == [mine.pk]
    assert permissions.can_see(subject, "membership_status_changes", "to_status")
    assert not permissions.can_see(subject, "membership_status_changes", "note")


def test_the_roles_hold_the_move_and_confirm_permissions(clerk):
    assert permissions.can(staff(clerk), "memberships.move_membership")
    assert permissions.can(staff(clerk), "memberships.confirm_membershipbatch")
    reader = staff(make_user("reader", "read_only"))
    assert permissions.can(reader, "memberships.view_membershipbatch")
    assert not permissions.can(reader, "memberships.move_membership")
    assert not permissions.can(reader, "memberships.confirm_membershipbatch")


# --- staff screens ---


def test_staff_move_a_membership_from_its_status_page(client, here, ada, regular):
    membership = joined(regular, ada)
    user = login(client, "membership")
    url = reverse("open_ams_memberships:status", args=[membership.pk])
    page = client.get(url)
    assert page.status_code == 200 and b"Regular" in page.content
    reason = StatusReason.objects.get(code="sanction")
    today = lifecycle.association_today()
    answer = client.post(url, {"to_status": "suspended", "reason": reason.pk, "effective_on": today.isoformat()})
    assert answer.status_code == 302
    membership.refresh_from_db()
    assert membership.status == S.SUSPENDED
    assert membership.status_changes.get().created_by == user
    refused = client.post(url, {"to_status": "applied", "reason": reason.pk, "effective_on": today.isoformat()})
    assert refused.status_code == 200  # not a choice from suspended


def test_staff_cancel_a_scheduled_move_on_the_status_page(client, here, ada, regular):
    membership = joined(regular, ada)
    later = move(membership, S.RESIGNED, reason="member_request", effective_on=D(2099, 1, 1))
    login(client, "membership")
    url = reverse("open_ams_memberships:status", args=[membership.pk])
    assert client.post(url, {"cancel": later.pk}).status_code == 302
    later.refresh_from_db()
    assert later.state == StatusChange.State.CANCELLED


def test_the_status_page_needs_the_move_permission(client, here, ada, regular):
    membership = joined(regular, ada)
    login(client, "read_only")
    assert client.get(reverse("open_ams_memberships:status", args=[membership.pk])).status_code != 200


def test_the_member_panel_links_to_the_status_page_and_shows_renamed_labels(client, here, ada, regular):
    membership = joined(regular, ada)
    StatusLabel.objects.filter(status="active").update(label="In good standing")
    login(client, "membership")
    page = client.get(reverse("open_ams_people:member", args=[ada.pk]))
    assert b"In good standing" in page.content
    assert reverse("open_ams_memberships:status", args=[membership.pk]).encode() in page.content


def test_staff_prepare_review_and_confirm_a_batch(client, here, ada, ben, regular):
    a, b = joined(regular, ada), joined(regular, ben)
    user = login(client, "membership")
    assert client.get(reverse("open_ams_memberships:batches")).status_code == 200
    reason = StatusReason.objects.get(code="non_payment")
    made = client.post(
        reverse("open_ams_memberships:batch_new"),
        {
            "title": "Terminate unpaid",
            "to_status": "terminated",
            "reason": reason.pk,
            "effective_on": lifecycle.association_today().isoformat(),
            "types": [regular.pk],
            "from_statuses": ["active"],
        },
    )
    assert made.status_code == 302
    batch = MembershipBatch.objects.get()
    url = reverse("open_ams_memberships:batch", args=[batch.pk])
    page = client.get(url)
    assert page.status_code == 200 and b"Ada" in page.content
    item_b = batch.items.get(membership=b)
    on_page = list(batch.items.values_list("pk", flat=True))
    kept = [pk for pk in on_page if pk != item_b.pk]
    assert client.post(url, {"on_page": on_page, "included": kept, "action": "confirm"}).status_code == 302
    a.refresh_from_db()
    b.refresh_from_db()
    assert (a.status, b.status) == (S.TERMINATED, S.ACTIVE)
    batch.refresh_from_db()
    assert batch.decided_by == user
    assert b"Confirmed" in client.get(url).content


def test_only_confirmers_decide_a_batch(client, here, ada, regular):
    batch = _batch([joined(regular, ada)])
    login(client, "read_only")
    url = reverse("open_ams_memberships:batch", args=[batch.pk])
    assert client.get(url).status_code == 200
    assert client.post(url, {"action": "confirm"}).status_code != 200
    batch.refresh_from_db()
    assert batch.state == MembershipBatch.State.PREPARED
    assert client.get(reverse("open_ams_memberships:batch_new")).status_code != 200


def test_the_settings_screens_rename_labels_and_reasons(client, here):
    login(client, "membership")
    label = StatusLabel.objects.get(status="lapsed")
    assert client.get(reverse("membership_status_labels:index")).status_code == 200
    assert client.get(reverse("membership_status_labels:add")).status_code != 200
    answer = client.post(reverse("membership_status_labels:edit", args=[label.pk]), {"label": "Expired"})
    assert answer.status_code == 302
    assert status_labels()["lapsed"] == "Expired"
    assert client.get(reverse("membership_status_reasons:index")).status_code == 200
    assert client.get(reverse("membership_status_reasons:add")).status_code == 200
