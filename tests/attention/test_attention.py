# SPDX-License-Identifier: AGPL-3.0-or-later
"""open_ams.attention: the "Needs attention" work queue (D-0069, D-0163): its sources (duplicates, import errors,
failed messages, membership batches, failed and stuck jobs), who sees them, the stored assignment, snooze and done,
the staff screen, the dashboard panel and the gauge. Names are invented."""

import datetime

import pytest
from django.urls import reverse
from django.utils import timezone

from open_ams import attention, permissions
from open_ams.attention.models import ItemState
from open_ams.imports.models import ImportRun
from open_ams.memberships import batches
from open_ams.memberships.models import MembershipBatch, MembershipType, MoveSource, Status
from open_ams.notifications.models import Message
from open_ams.people.models import DuplicatePair, Person
from open_ams.permissions import SYNC_SUBJECT, staff
from tests.jobs.test_jobs import make_job
from tests.memberships.test_lifecycle import here  # noqa: F401 (fixture)
from tests.memberships.test_memberships import join, login, make_user

pytestmark = pytest.mark.django_db

SECRET = "quill.private@example.org"


@pytest.fixture
def pair() -> DuplicatePair:
    a = Person.objects.create(given_name="Ada", family_name="Quill")
    b = Person.objects.create(given_name="Ada", family_name="Quil")
    a, b = sorted((a, b), key=lambda p: p.pk)
    return DuplicatePair.objects.create(person_a=a, person_b=b, similar_name=True)


def _batch(here_) -> MembershipBatch:
    regular = MembershipType.objects.create(code="regular", label="Regular")
    ada = Person.objects.create(given_name="Ben", family_name="Orchard")
    membership = join(regular, ada, joined=datetime.date(2025, 1, 1), status=Status.ACTIVE)
    return batches.prepare_batch(
        title="Suspend: CE not complete",
        to_status=Status.SUSPENDED,
        reason="requirement_not_met",
        effective_on=datetime.date(2026, 6, 10),
        memberships=[membership],
        source=MoveSource.JOB,
    )


def _kinds(subject) -> dict[str, list[str]]:
    rows, _more = attention.queue(subject)
    found: dict[str, list[str]] = {}
    for row in rows:
        found.setdefault(row.kind, []).append(row.item.key)
    return found


# --- sources ---


def test_every_first_source_is_registered():
    kinds = [s.kind for s in attention.sources()]
    for kind in (
        "membership_batches",
        "duplicate_pairs",
        "import_errors",
        "failed_messages",
        "failed_jobs",
        "stuck_jobs",
    ):
        assert kind in kinds


def test_a_kind_is_registered_once():
    with pytest.raises(ValueError, match="twice"):
        attention.register_source(attention.source("duplicate_pairs"))


def test_open_duplicate_pairs_need_attention_and_dismissed_ones_do_not(pair):
    other = DuplicatePair.objects.create(
        person_a=Person.objects.create(given_name="Cy"),
        person_b=Person.objects.create(given_name="Cy"),
        status=DuplicatePair.Status.DISMISSED,
    )
    found = _kinds(SYNC_SUBJECT)["duplicate_pairs"]
    assert found == [str(pair.pk)]
    assert str(other.pk) not in found
    row = next(r for r in attention.queue(SYNC_SUBJECT)[0] if r.kind == "duplicate_pairs")
    assert "Ada" not in str(row.item.title) and "Quill" not in str(row.item.title)
    assert row.item.url == reverse("open_ams_people:merge", args=[pair.person_a_id, pair.person_b_id])


def test_failed_imports_and_imports_with_refused_rows_need_attention():
    failed = ImportRun.objects.create(importer="people", filename="a.csv", status="failed", error="DatabaseError")
    refused = ImportRun.objects.create(importer="people", filename="b.csv", status="finished", counts={"error": 2})
    ImportRun.objects.create(importer="people", filename="c.csv", status="finished", counts={"error": 0, "create": 3})
    ImportRun.objects.create(importer="people", filename="d.csv", status="tested")
    assert sorted(_kinds(SYNC_SUBJECT)["import_errors"]) == sorted([str(failed.pk), str(refused.pk)])


def test_failed_bounced_and_complained_messages_need_attention_without_the_address():
    person = Person.objects.create(given_name="Ada")
    made = {
        status: Message.objects.create(
            kind="test",
            topic="test",
            to_address=SECRET,
            template_key="test",
            backend="direct",
            status=status,
            person=person,
        )
        for status in ("failed", "bounced", "complained", "delivered", "queued")
    }
    rows = [r for r in attention.queue(SYNC_SUBJECT)[0] if r.kind == "failed_messages"]
    assert sorted(r.item.key for r in rows) == sorted(str(made[s].pk) for s in ("failed", "bounced", "complained"))
    assert all(SECRET not in f"{r.item.title} {r.item.detail}" for r in rows)
    assert rows[0].item.url == reverse("open_ams_people:member", args=[person.pk])


def test_batches_waiting_for_review_need_attention_until_decided(here):  # noqa: F811
    batch = _batch(here)
    assert _kinds(SYNC_SUBJECT)["membership_batches"] == [str(batch.pk)]
    batches.cancel_batch(batch, by=make_user("clerk", "membership"))
    assert "membership_batches" not in _kinds(SYNC_SUBJECT)


def test_failed_and_stuck_jobs_need_attention():
    failed = make_job("failed")
    stuck = make_job("todo", datetime.timedelta(hours=2))
    found = _kinds(SYNC_SUBJECT)
    assert found["failed_jobs"] == [str(failed)]
    assert found["stuck_jobs"] == [str(stuck)]


def test_a_source_lists_at_most_max_items_and_says_there_are_more(monkeypatch, pair):
    monkeypatch.setattr("open_ams.attention.core.MAX_ITEMS", 0)
    rows, more = attention.queue(SYNC_SUBJECT, ["duplicate_pairs"])
    assert rows == [] and more == {"duplicate_pairs"}


# --- who sees what ---


def test_each_source_needs_its_own_permission():
    executive = staff(make_user("exec", "executive"))
    reader = staff(make_user("reader", "read_only"))
    assert "failed_jobs" in [s.kind for s in attention.visible_sources(executive)]
    seen = [s.kind for s in attention.visible_sources(reader)]
    assert "failed_jobs" not in seen and "duplicate_pairs" not in seen and "membership_batches" not in seen
    assert "import_errors" in seen
    assert attention.visible_sources(staff(make_user("nobody"))) == []
    assert permissions.can(executive, "attention.view_job_problems")


# --- states and counts ---


def test_done_items_leave_the_queue_and_snoozed_ones_leave_the_counts(pair):
    assert attention.open_counts(SYNC_SUBJECT)["duplicate_pairs"] == 1
    state = ItemState.objects.create(
        kind="duplicate_pairs", key=str(pair.pk), snoozed_until=timezone.now() + datetime.timedelta(days=1)
    )
    assert attention.open_counts(SYNC_SUBJECT)["duplicate_pairs"] == 0
    assert _kinds(SYNC_SUBJECT)["duplicate_pairs"] == [str(pair.pk)]  # still listed, as snoozed
    state.snoozed_until, state.done_at = None, timezone.now()
    state.save()
    assert "duplicate_pairs" not in _kinds(SYNC_SUBJECT)


def test_the_gauge_counts_open_items_by_kind(client, settings, pair):
    settings.METRICS_TOKEN = "t"
    text = client.get("/metrics", HTTP_AUTHORIZATION="Bearer t").content.decode()
    assert 'open_ams_attention_items{kind="duplicate_pairs"} 1.0' in text
    assert 'open_ams_attention_items{kind="failed_jobs"} 0.0' in text


# --- the staff screen ---

URL = reverse("open_ams_attention:queue")
PAIR = b"Possible duplicate: member records"


def _post(client, kind, key, **data):
    return client.post(URL, {"kind": kind, "key": key, **data})


def test_staff_see_the_queue_and_filter_it(client, here, pair):  # noqa: F811
    batch = _batch(here)
    user = login(client, "membership")
    page = client.get(URL)
    assert page.status_code == 200
    assert b"Suspend: CE not complete" in page.content and PAIR in page.content
    only = client.get(URL, {"kind": "membership_batches"})
    assert b"Suspend: CE not complete" in only.content and PAIR not in only.content
    assert _post(client, "membership_batches", str(batch.pk), action="assign", assigned_to=user.pk).status_code == 302
    mine = client.get(URL, {"assignee": "me"})
    assert b"Suspend: CE not complete" in mine.content and PAIR not in mine.content
    nobody = client.get(URL, {"assignee": "none"})
    assert b"Suspend: CE not complete" not in nobody.content and PAIR in nobody.content
    old = client.get(URL, {"age": "30"})
    assert PAIR not in old.content


def test_staff_snooze_wake_and_finish_an_item(client, pair):
    login(client, "membership")
    key = str(pair.pk)
    assert _post(client, "duplicate_pairs", key, action="snooze", days="7").status_code == 302
    assert PAIR not in client.get(URL).content
    assert PAIR in client.get(URL, {"snoozed": "on"}).content
    _post(client, "duplicate_pairs", key, action="wake")
    assert PAIR in client.get(URL).content
    _post(client, "duplicate_pairs", key, action="done")
    assert PAIR not in client.get(URL, {"snoozed": "on"}).content
    state = ItemState.objects.get(kind="duplicate_pairs", key=key)
    assert state.done_by is not None and state.done_at is not None


def test_staff_change_only_items_their_sources_give_them(client, pair):
    login(client, "read_only")
    _post(client, "duplicate_pairs", str(pair.pk), action="done")  # refused: Wagtail redirects a PermissionDenied
    assert not ItemState.objects.exists()
    assert _post(client, "import_errors", "999999", action="done").status_code == 302  # no such item: nothing stored
    assert _post(client, "no_such_kind", "1", action="done").status_code == 404
    assert not ItemState.objects.exists()


def test_the_queue_needs_a_source_the_user_may_see(client):
    client.force_login(make_user("nobody"))
    assert client.get(URL).status_code != 200


def test_the_dashboard_shows_open_counts(client, pair):
    login(client, "membership")
    home = client.get(reverse("wagtailadmin_home"))
    assert b"Needs attention" in home.content
    assert b"Possible duplicates" in home.content
