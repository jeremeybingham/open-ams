# SPDX-License-Identifier: AGPL-3.0-or-later
# ruff: noqa: F811  (the fixtures imported from the reports and memberships tests)
"""JSON output and published reports (#80, D-0080, D-0081, D-0107, D-0108, D-0173): the JSON layout and staff
JSON/NDJSON exports; publishing, the API fetch with its hybrid refresh, shared runs, ETags and caching; parameters
in the query string; the publisher's permissions and stopping; secret URLs; webhook pushes with signatures, retries
and the work queue; pruning; the staff screens. Names are invented."""

import datetime
import json
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.http import QueryDict
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone

from open_ams.api import service as api_service
from open_ams.attention.core import queue
from open_ams.history.models import AccessRecord
from open_ams.lists.models import SavedList, Sharing
from open_ams.permissions import staff
from open_ams.reporting import FieldType
from open_ams.reporting import output as layout
from open_ams.reports import definition as spec
from open_ams.reports import publishing, webhooks
from open_ams.reports.models import (
    DeliveryState,
    Publication,
    PublishedRun,
    RunMode,
    RunState,
    WebhookDelivery,
)
from tests.helpers import with_mfa
from tests.memberships.test_memberships import here, make_user  # noqa: F401 (here is a fixture)
from tests.reports.test_reports import by_type_and_status, clerk, counter, folk, make_report, members_list  # noqa: F401

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def media(tmp_path):
    with override_settings(MEDIA_ROOT=tmp_path, WAGTAILADMIN_BASE_URL="https://ams.example.org"):
        yield


def summary_report(owner) -> object:
    return make_report(owner, by_type_and_status(), sharing=Sharing.STAFF)


def publish(owner, report=None, **fields) -> Publication:
    return publishing.publish(owner, key=fields.pop("key", "members"), report=report, **fields)


def api_client_for(owner, *publications) -> dict:
    client, token = api_service.create_client(owner, name="Feed reader", access={})
    client.published_reports.set(publications)
    return {"HTTP_AUTHORIZATION": f"Bearer {token}"}


def latest_url(key: str, fmt: str = "json") -> str:
    return reverse("api-v1:report_latest", kwargs={"key": key, "fmt": fmt})


# --- the layout ---


def test_values_follow_the_layout():
    moment = datetime.datetime(2026, 3, 1, 9, 30, tzinfo=datetime.timezone(datetime.timedelta(hours=-5)))
    assert layout.value(FieldType.DATETIME, moment) == "2026-03-01T14:30:00Z"
    assert layout.value(FieldType.DATETIME, "2026-03-01T14:30:00+00:00") == "2026-03-01T14:30:00Z"
    assert layout.value(FieldType.DATE, datetime.date(2026, 3, 1)) == "2026-03-01"
    assert layout.value(FieldType.MONEY, Decimal("12.50")) == "12.50"
    assert layout.value(FieldType.DECIMAL, 2.5) == "2.5"
    assert layout.value(FieldType.MONEY, 3) == "3"
    assert layout.value(FieldType.INTEGER, 3) == 3
    assert layout.value(FieldType.TEXT, None) is None
    assert layout.unique_keys(["count", "count", "type"]) == ["count", "count~2", "type"]


def test_a_summary_report_exports_as_json_keyed_by_field(client, folk, clerk):
    report = summary_report(clerk)
    with_mfa(clerk)
    client.force_login(clerk)
    response = client.get(reverse("open_ams_reports:export", args=[report.pk, "json"]))
    assert response["Content-Type"] == layout.JSON_TYPE
    data = json.loads(response.content)
    assert (data["format"], data["version"]) == ("open-ams.report", 1)
    assert [(c["key"], c["role"]) for c in data["columns"]] == [
        ("type", "group"), ("status", "group"), ("count", "summary"),
    ]  # fmt: skip
    assert data["columns"][1]["choices"]["active"]
    assert {"type": "Regular", "status": "active", "count": 1} in data["rows"]
    assert data["total"]["count"] == 3 and data["subtotals"]
    assert data["meta"]["shape"] == "summary" and data["meta"]["time_zone"]
    assert AccessRecord.objects.filter(action="export_json").count() == 1


def test_a_list_report_and_a_saved_list_export_as_ndjson(client, folk, clerk):
    report = make_report(clerk, members_list())
    with_mfa(clerk)
    client.force_login(clerk)
    lines = client.get(reverse("open_ams_reports:export", args=[report.pk, "ndjson"])).content.decode().splitlines()
    head = json.loads(lines[0])
    assert [c["key"] for c in head["columns"]] == ["person.given_name", "type", "joined_on"]
    rows = [json.loads(line)["row"] for line in lines[1:]]
    assert len(rows) == 3 and all(len(r["joined_on"]) == 10 for r in rows)

    saved = SavedList.objects.create(
        name="Everyone", owner=clerk, source="memberships", definition={"version": 1, "filter": {"all": []}},
        columns=["person.given_name", "status"],
    )  # fmt: skip
    response = client.get(reverse("open_ams_lists:export", args=[saved.pk, "ndjson"]))
    lines = b"".join(response.streaming_content).decode().splitlines()
    assert json.loads(lines[0])["meta"]["row_count"] == 3 and len(lines) == 4
    whole = client.get(reverse("open_ams_lists:export", args=[saved.pk, "json"]))
    whole = json.loads(b"".join(whole.streaming_content))
    assert len(whole["rows"]) == 3 and set(whole["rows"][0]) == {"person.given_name", "status"}


# --- publishing ---


def test_only_staff_allowed_to_publish_may_publish(folk, clerk, counter):
    report = summary_report(clerk)
    assert publishing.may_publish(clerk) and not publishing.may_publish(counter)
    with pytest.raises(ValidationError):
        publish(counter, report)
    pub = publish(clerk, report)
    assert pub.publisher == clerk and pub.keep_runs == 20 and pub.keep_days == 90


def test_a_client_reads_only_the_reports_named_on_it(client, folk, clerk):
    pub = publish(clerk, summary_report(clerk))
    other = publish(clerk, make_report(clerk, members_list()), key="others")
    auth = api_client_for(clerk, pub)
    assert client.get(latest_url("members"), **auth).status_code == 200
    assert client.get(latest_url("others"), **auth).status_code == 404
    assert client.get(latest_url("members")).status_code == 401
    listed = client.get(reverse("api-v1:list_reports"), **auth).json()
    assert [p["key"] for p in listed] == ["members"]
    assert other.runs.count() == 0


def test_a_fresh_result_is_shared_and_cached(client, folk, clerk):
    pub = publish(clerk, summary_report(clerk))
    auth = api_client_for(clerk, pub)
    first = client.get(latest_url("members"), **auth)
    assert first.status_code == 200 and first.json()["total"]["count"] == 3
    assert first["Cache-Control"].startswith("private, max-age=") and first["Last-Modified"]
    second = client.get(latest_url("members", "csv"), **auth)
    assert second["X-Open-AMS-Run"] == first["X-Open-AMS-Run"]  # one run, many formats
    assert PublishedRun.objects.count() == 1
    again = client.get(latest_url("members"), HTTP_IF_NONE_MATCH=first["ETag"], **auth)
    assert again.status_code == 304
    for fmt in ("ndjson", "xlsx", "pdf"):
        assert client.get(latest_url("members", fmt), **auth).status_code == 200


def test_an_old_result_is_run_again(folk, clerk):
    pub = publish(clerk, summary_report(clerk))
    first = publishing.fetch(pub, {}).run
    PublishedRun.objects.filter(pk=first.pk).update(finished_at=timezone.now() - datetime.timedelta(hours=2))
    second = publishing.fetch(pub, {}).run
    assert second.pk != first.pk and second.mode == RunMode.INLINE


def test_parameters_come_from_the_query_string(client, folk, clerk):
    definition = members_list(
        filter={"all": [{"field": "joined_on", "op": "after", "value": {"param": "since"}}]},
        parameters=[{"key": "since", "label": "Joined since", "default": "2020-01-01"}],
    )
    pub = publish(clerk, make_report(clerk, definition))
    auth = api_client_for(clerk, pub)
    every = client.get(latest_url("members"), **auth).json()
    some = client.get(latest_url("members") + "?since=2026-01-01", **auth).json()
    assert (every["meta"]["row_count"], some["meta"]["row_count"]) == (3, 2)
    assert some["meta"]["parameters"] == {"since": "2026-01-01"}
    assert PublishedRun.objects.values("parameters_key").distinct().count() == 2
    assert client.get(latest_url("members") + "?colour=red", **auth).status_code == 422
    assert client.get(latest_url("members") + "?since=someday", **auth).status_code == 422


def test_a_big_report_runs_in_the_background_and_old_results_are_served_meanwhile(client, folk, clerk):
    pub = publish(clerk, make_report(clerk, members_list()))
    auth = api_client_for(clerk, pub)
    with override_settings(REPORT_INLINE_ROWS=1):
        waiting = client.get(latest_url("members"), **auth)
        assert waiting.status_code == 202
        run = PublishedRun.objects.get()
        assert waiting["Location"] == reverse("api-v1:report_run", kwargs={"key": "members", "run": run.uuid})
        assert client.get(latest_url("members"), **auth).status_code == 202  # the same run, not a second
        assert PublishedRun.objects.count() == 1
        status = client.get(waiting["Location"], **auth).json()
        assert status["state"] == "queued" and status["links"] == {}

        publishing.run_in_background(run.pk)
        run.refresh_from_db()
        assert (run.state, run.mode, run.rows) == (RunState.DONE, RunMode.BACKGROUND, 3)
        served = client.get(latest_url("members"), **auth)
        assert served.status_code == 200 and served["X-Open-AMS-Run"] == str(run.uuid)
        file = client.get(
            reverse("api-v1:report_run_file", kwargs={"key": "members", "run": run.uuid, "fmt": "csv"}), **auth
        )
        assert file.status_code == 200

        PublishedRun.objects.filter(pk=run.pk).update(finished_at=timezone.now() - datetime.timedelta(hours=2))
        stale = client.get(latest_url("members"), **auth)
        assert stale.status_code == 200 and stale["X-Open-AMS-Stale"] == "1"
        assert PublishedRun.objects.filter(state=RunState.QUEUED).count() == 1


def test_post_run_starts_or_joins_a_background_run(client, folk, clerk):
    pub = publish(clerk, summary_report(clerk))
    auth = api_client_for(clerk, pub)
    url = reverse("api-v1:report_request_run", kwargs={"key": "members"})
    first, second = client.post(url, **auth), client.post(url, **auth)
    assert first.status_code == second.status_code == 202
    assert first["Location"] == second["Location"]
    assert PublishedRun.objects.get().state == RunState.QUEUED


# --- the publisher's permissions ---


def test_a_publication_whose_publisher_lost_a_permission_stops_until_taken_over(client, folk, clerk):
    pub = publish(clerk, summary_report(clerk))
    auth = api_client_for(clerk, pub)
    clerk.groups.clear()
    response = client.get(latest_url("members"), **auth)
    assert response.status_code == 503
    pub.refresh_from_db()
    assert pub.stopped_at is not None and pub.stop_reason
    boss = make_user("boss", "executive")
    assert len(queued(boss, "stopped_publications")) == 1
    publishing.take_over(boss, pub)
    pub.refresh_from_db()
    assert (pub.publisher, pub.stopped_at) == (boss, None)
    assert client.get(latest_url("members"), **auth).status_code == 200


def test_a_publisher_who_left_stops_it(folk, clerk):
    pub = publish(clerk, summary_report(clerk))
    clerk.is_active = False
    clerk.save()
    pub.refresh_from_db()
    with pytest.raises(publishing.Stopped):
        publishing.fetch(pub, {})
    assert Publication.objects.get().stopped_at is not None


def test_it_runs_with_the_publishers_permissions_not_the_clients(client, folk, clerk):
    pub = publish(clerk, make_report(clerk, members_list()))
    client_obj, token = api_service.create_client(clerk, name="Narrow", access={}, record_scopes=["current_members"])
    client_obj.published_reports.set([pub])
    rows = client.get(latest_url("members"), HTTP_AUTHORIZATION=f"Bearer {token}").json()["rows"]
    assert len(rows) == 3  # the client's record scopes do not narrow a published report


# --- secret URLs ---


def test_only_a_report_without_personal_fields_gets_a_secret_url(client, folk, clerk):
    plain = publish(clerk, make_report(clerk, by_type_and_status(groups=[{"field": "type"}])), key="by-type")
    personal = publish(clerk, make_report(clerk, members_list()), key="people")
    with pytest.raises(ValidationError):
        publishing.set_secret(personal)
    token = publishing.set_secret(plain)
    url = reverse("api-v1:report_secret", kwargs={"key": "by-type", "secret": token, "fmt": "json"})
    assert client.get(url).json()["total"]["count"] == 3
    wrong = reverse(
        "api-v1:report_secret",
        kwargs={"key": "by-type", "secret": ("y" if token[0] == "x" else "x") + token[1:], "fmt": "json"},
    )
    assert client.get(wrong).status_code == 404
    publishing.clear_secret(plain)
    assert client.get(url).status_code == 404


def test_a_secret_url_stops_working_once_a_personal_field_is_added(client, folk, clerk):
    report = make_report(clerk, by_type_and_status(groups=[{"field": "type"}]))
    pub = publish(clerk, report, key="by-type")
    token = publishing.set_secret(pub)
    report.definition = spec.normalize(members_list())
    report.save()
    url = reverse("api-v1:report_secret", kwargs={"key": "by-type", "secret": token, "fmt": "json"})
    assert client.get(url).status_code == 404


# --- webhooks ---


class Posts(list):
    """What the fake ``_post`` sent, and the statuses it answers with next (200 when none are left)."""

    def __init__(self):
        super().__init__()
        self.answers: list[int] = []


def queued(user, kind: str) -> list:
    return [q.item for q in queue(staff(user), [kind])[0]]


@pytest.fixture
def posts(monkeypatch):
    sent = Posts()

    def post(url, body, headers):
        sent.append((url, body, headers))
        return sent.answers.pop(0) if sent.answers else 200

    monkeypatch.setattr(webhooks, "_post", post)
    return sent


def test_each_finished_run_is_pushed_once_signed(folk, clerk, posts):
    pub = publish(clerk, summary_report(clerk))
    target = webhooks.add_target(pub, "https://hooks.example.org/in", send_body=True)
    run = publishing.fetch(pub, {}).run
    delivery = WebhookDelivery.objects.get()
    assert delivery.run == run
    webhooks.queue(run)
    assert WebhookDelivery.objects.count() == 1  # the run's ID is the idempotency key
    webhooks.deliver(delivery.pk)
    url, body, headers = posts[0]
    assert url == "https://hooks.example.org/in"
    assert headers["Idempotency-Key"] == str(run.uuid)
    assert webhooks.verify(target.secret, headers["X-Open-AMS-Signature"], body)
    assert not webhooks.verify("wrong", headers["X-Open-AMS-Signature"], body)
    sent = json.loads(body)
    assert sent["event"] == "report.run" and sent["data"]["total"]["count"] == 3
    assert sent["links"]["json"].startswith("https://ams.example.org/api/v1/reports/members/runs/")
    delivery.refresh_from_db()
    assert delivery.state == DeliveryState.DELIVERED
    webhooks.deliver(delivery.pk)
    assert len(posts) == 1


def test_a_failing_push_is_retried_then_waits_in_the_work_queue(folk, clerk, posts):
    pub = publish(clerk, summary_report(clerk))
    webhooks.add_target(pub, "https://hooks.example.org/in")
    publishing.fetch(pub, {})
    delivery = WebhookDelivery.objects.get()
    posts.answers.extend([500] * 6)
    for attempt in range(6):
        WebhookDelivery.objects.filter(pk=delivery.pk).update(next_attempt_at=timezone.now())
        assert webhooks.due() == ([delivery.pk] if attempt < 6 else [])
        webhooks.deliver(delivery.pk)
        delivery.refresh_from_db()
        if attempt == 0:
            assert delivery.state == DeliveryState.PENDING and delivery.next_attempt_at > timezone.now()
            assert "data" not in json.loads(posts[0][1])  # only links unless asked
    assert (delivery.state, delivery.attempts, delivery.last_status) == (DeliveryState.FAILED, 6, 500)
    boss = make_user("boss", "executive")
    assert len(queued(boss, "failed_report_webhooks")) == 1
    webhooks.retry(delivery)
    webhooks.deliver(delivery.pk)
    delivery.refresh_from_db()
    assert delivery.state == DeliveryState.DELIVERED


def test_a_webhook_needs_https(folk, clerk):
    pub = publish(clerk, summary_report(clerk))
    with pytest.raises(ValidationError):
        webhooks.add_target(pub, "http://hooks.example.org/in")


# --- retention ---


def test_old_runs_beyond_the_last_ones_kept_are_pruned(folk, clerk):
    pub = publish(clerk, summary_report(clerk), keep_runs=2, keep_days=90)
    for _ in range(4):
        run = publishing.fetch(pub, {}).run
        PublishedRun.objects.filter(pk=run.pk).update(finished_at=timezone.now() - datetime.timedelta(hours=2))
    assert PublishedRun.objects.count() == 4
    assert publishing.prune() == 0  # all within 90 days
    later = timezone.now() + datetime.timedelta(days=100)
    assert publishing.prune(later) == 2
    assert PublishedRun.objects.count() == 2


# --- staff screens ---


def test_staff_publish_from_the_report_page_and_give_a_client_access(client, folk, clerk):
    report = make_report(clerk, by_type_and_status(groups=[{"field": "type"}]), sharing=Sharing.STAFF)
    with_mfa(clerk)
    client.force_login(clerk)
    page = client.get(reverse("open_ams_reports:report", args=[report.pk]))
    assert reverse("open_ams_reports:publish").encode() in page.content
    response = client.post(
        reverse("open_ams_reports:publish"),
        {"report": report.pk, "key": "by-type", "max_age_minutes": 30, "keep_runs": 20, "keep_days": 90},
    )
    pub = Publication.objects.get()
    assert response.status_code == 302 and (pub.key, pub.max_age_minutes) == ("by-type", 30)
    assert client.get(reverse("open_ams_reports:publication", args=[pub.pk])).status_code == 200
    assert client.get(reverse("open_ams_reports:published")).status_code == 200
    client.post(reverse("open_ams_reports:publication_add_webhook", args=[pub.pk]), {"url": "https://h.example.org/"})
    assert pub.webhooks.count() == 1
    client.post(reverse("open_ams_reports:publication_secret", args=[pub.pk]))
    pub.refresh_from_db()
    assert pub.secret

    api = api_service.create_client(clerk, name="Feed", access={})[0]
    client.post(
        reverse("open_ams_api:client", args=[api.pk]),
        {"name": "Feed", "description": "", "rate_limit": 60, "published_reports": [pub.pk]},
    )
    assert list(api.published_reports.all()) == [pub]

    client.post(reverse("open_ams_reports:publication_unpublish", args=[pub.pk]))
    assert not Publication.objects.exists()


def test_staff_without_the_permission_cannot_publish(client, folk, clerk, counter):
    report = summary_report(clerk)
    with_mfa(counter)
    client.force_login(counter)
    client.post(reverse("open_ams_reports:publish"), {"report": report.pk, "key": "x", "max_age_minutes": 1,
                                                       "keep_runs": 1, "keep_days": 1})  # fmt: skip
    assert not Publication.objects.exists()


def test_query_strings_for_a_saved_list_are_refused(folk, clerk):
    saved = SavedList.objects.create(
        name="Everyone", owner=clerk, source="memberships", definition={"version": 1, "filter": {"all": []}},
        columns=["status"],
    )  # fmt: skip
    pub = publishing.publish(clerk, key="everyone", saved_list=saved)
    with pytest.raises(publishing.BadParameters):
        publishing.parameters_from(pub, QueryDict("since=2026-01-01"))
    run = publishing.fetch(pub, {}).run
    assert run.rows == 3
