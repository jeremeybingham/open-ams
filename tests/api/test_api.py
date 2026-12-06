# SPDX-License-Identifier: AGPL-3.0-or-later
"""The first API endpoints and API client tokens (#79, D-0107, D-0108, D-0172): tokens made once, stored hashed,
refused when wrong, expired or revoked; access per resource; the field policy and record scopes of the client; the
rate limit; the call log and its pruning; paging; merged people; the OpenAPI document; the staff screens. Names are
invented."""

import datetime

import pytest
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone

from open_ams.api import service
from open_ams.api.models import ApiCall, ApiClient
from open_ams.api.retention import prune_api_calls
from open_ams.core.models import SensitiveField
from open_ams.memberships.models import MembershipType, Status
from open_ams.people.merge import merge_people
from open_ams.people.models import ContactType, EmailAddress, Person
from open_ams.permissions import api_client, can_see, scoped, staff
from tests.helpers import with_mfa
from tests.memberships.test_memberships import here, join, make_user  # noqa: F401 (here is a fixture)

pytestmark = pytest.mark.django_db

D = datetime.date
READ_ALL = {"people": "read", "memberships": "read"}


@pytest.fixture
def folk(here):  # noqa: F811
    SensitiveField.objects.create(source="people", field="birth_date")
    regular = MembershipType.objects.create(code="regular", label="Regular")
    ada = Person.objects.create(given_name="Ada", family_name="Quill", birth_date=D(1980, 6, 15))
    ben = Person.objects.create(given_name="Ben", family_name="Rook")
    cal = Person.objects.create(given_name="Cal", family_name="Stone")
    EmailAddress.objects.create(
        person=ada, email="ada@example.org", type=ContactType.objects.get(kind="email", code="home"), is_preferred=True
    )
    join(regular, ada, D(2025, 1, 10))
    join(regular, ben, D(2024, 3, 5), status=Status.LAPSED, ended_on=D(2025, 6, 1))
    return {"ada": ada, "ben": ben, "cal": cal}


@pytest.fixture
def owner():
    return make_user("clerk", "executive")


def make(owner, **fields) -> tuple[ApiClient, dict]:
    fields.setdefault("access", READ_ALL)
    client, token = service.create_client(owner, name=fields.pop("name", "Sync"), **fields)
    return client, {"HTTP_AUTHORIZATION": f"Bearer {token}"}


# --- tokens ---


def test_a_token_is_stored_only_as_its_prefix_and_hash(owner):
    client, auth = make(owner)
    token = auth["HTTP_AUTHORIZATION"].removeprefix("Bearer ")
    assert token.startswith(f"oams_{client.prefix}_")
    stored = ApiClient.objects.get(pk=client.pk)
    assert token not in str(stored.__dict__)
    assert service.authenticate(token) == client
    assert service.authenticate(token[:-1] + ("A" if token[-1] != "A" else "B")) is None
    assert service.authenticate("oams_nothing") is None


def test_missing_wrong_expired_and_revoked_tokens_are_refused(client, folk, owner):
    url = "/api/v1/people/"
    assert client.get(url).status_code == 401
    assert client.get(url, HTTP_AUTHORIZATION="Bearer oams_00000000_nope").status_code == 401
    _expired, auth = make(owner, name="Old", expires_at=timezone.now() - datetime.timedelta(minutes=1))
    assert client.get(url, **auth).status_code == 401
    live, auth = make(owner)
    assert client.get(url, **auth).status_code == 200
    service.revoke(live)
    assert client.get(url, **auth).status_code == 401


def test_a_client_without_access_to_a_resource_is_forbidden(client, folk, owner):
    _, auth = make(owner, access={"memberships": "read"})
    assert client.get("/api/v1/people/", **auth).status_code == 403
    assert client.get("/api/v1/memberships/", **auth).status_code == 200


# --- what a client reads ---


def test_people_come_with_the_fields_the_client_may_see_and_never_a_sensitive_one(client, folk, owner):
    _, auth = make(owner)
    body = client.get("/api/v1/people/", **auth).json()
    assert body["count"] == 3
    ada = body["results"][0]
    assert ada["uuid"] == str(folk["ada"].uuid)
    assert ada["given_name"] == "Ada"
    email = EmailAddress.objects.get(person=folk["ada"])
    assert ada["email_addresses"] == [
        {"uuid": str(email.uuid), "email": "ada@example.org", "type": "home", "is_preferred": True}
    ]
    assert "birth_date" not in ada  # sensitive: a token never holds view_sensitive (D-0101)
    assert "account" not in ada


def test_a_client_never_acts_as_a_staff_user(folk, owner):
    record, _ = make(owner)
    subject = service.subject(record)
    assert subject.user is None and subject.client == record
    assert can_see(subject, "people", "given_name")
    assert not can_see(api_client(record, permissions=set(), scopes=None), "people", "given_name")


def test_record_scopes_limit_a_client_to_current_members(client, folk, owner):
    _, auth = make(owner, record_scopes=["current_members", "current_memberships"])
    people = client.get("/api/v1/people/", **auth).json()
    assert [p["given_name"] for p in people["results"]] == ["Ada"]
    memberships = client.get("/api/v1/memberships/", **auth).json()
    assert [m["person"] for m in memberships["results"]] == [str(folk["ada"].uuid)]
    assert client.get(f"/api/v1/people/{folk['ben'].uuid}/", **auth).status_code == 404


def test_a_scope_on_people_leaves_other_sources_open_and_an_unknown_scope_finds_nothing(folk, owner):
    record, _ = make(owner, record_scopes=["current_members"])
    assert scoped(service.subject(record), "memberships").count() == 2
    record.record_scopes = ["no_such_scope"]
    assert not scoped(service.subject(record), "people").exists()


def test_memberships_filter_by_person_status_and_change_time(client, folk, owner):
    _, auth = make(owner)
    url = "/api/v1/memberships/"
    lapsed = client.get(url, {"status": "lapsed"}, **auth).json()
    assert [m["person"] for m in lapsed["results"]] == [str(folk["ben"].uuid)]
    mine = client.get(url, {"person": str(folk["ada"].uuid)}, **auth).json()
    assert mine["count"] == 1
    one = client.get(f"{url}{mine['results'][0]['uuid']}/", **auth).json()
    assert one["type_code"] == "regular" and one["status"] == "active"
    later = (timezone.now() + datetime.timedelta(hours=1)).isoformat()
    assert client.get(url, {"updated_since": later}, **auth).json()["count"] == 0


def test_paging_and_bad_paging(client, folk, owner):
    _, auth = make(owner)
    page = client.get("/api/v1/people/", {"limit": 2, "offset": 1}, **auth).json()
    assert page["count"] == 3
    assert [p["given_name"] for p in page["results"]] == ["Ben", "Cal"]
    assert client.get("/api/v1/people/", {"limit": 500}, **auth).status_code == 422
    assert client.get("/api/v1/people/", {"offset": -1}, **auth).status_code == 422


def test_a_merged_person_redirects_to_the_person_kept(client, folk, owner):
    _, auth = make(owner)
    merged_uuid = folk["cal"].uuid
    merge_people(folk["ada"], folk["cal"], by=staff(owner))
    answer = client.get(f"/api/v1/people/{merged_uuid}/", **auth)
    assert answer.status_code == 301
    assert answer["Location"] == f"/api/v1/people/{folk['ada'].uuid}/"
    assert client.get(f"/api/v1/people/{Person().uuid}/", **auth).status_code == 404


# --- limit, log, retention ---


def test_calls_over_the_rate_limit_get_429(client, folk, owner):
    _, auth = make(owner, rate_limit=2)
    codes = [client.get("/api/v1/people/", **auth).status_code for _ in range(3)]
    assert codes == [200, 200, 429]
    assert client.get("/api/v1/people/", **auth)["Retry-After"] == "60"


def test_every_call_is_logged_by_route_never_by_path(client, folk, owner):
    record, auth = make(owner)
    client.get(f"/api/v1/people/{folk['ada'].uuid}/", **auth)
    client.get("/api/v1/people/")
    calls = list(ApiCall.objects.order_by("at").values("client", "method", "route", "status"))
    assert calls == [
        {"client": record.pk, "method": "GET", "route": "api/v1/people/<uuidstr:person>/", "status": 200},
        {"client": None, "method": "GET", "route": "api/v1/people/", "status": 401},
    ]
    assert str(folk["ada"].uuid) not in str(calls)
    assert service.last_call(record) is not None


def test_calls_are_pruned_after_the_retention_period(owner):
    record, _ = make(owner)
    old = timezone.now() - datetime.timedelta(days=366)
    ApiCall.objects.create(client=record, at=old, method="GET", route="r", status=200, duration_ms=1)
    ApiCall.objects.create(client=record, method="GET", route="r", status=200, duration_ms=1)
    assert prune_api_calls() == 1
    with override_settings(RETENTION_API_CALLS_DAYS=0):
        assert prune_api_calls() == 1


def test_the_openapi_document_is_served_and_names_the_bearer_scheme(client):
    document = client.get("/api/v1/openapi.json").json()
    assert {"/api/v1/people/", "/api/v1/memberships/"} <= set(document["paths"])
    assert document["components"]["securitySchemes"]["TokenAuth"]["scheme"] == "bearer"
    assert client.get("/api/v1/docs").status_code == 404


# --- staff screens ---


def test_staff_make_a_client_and_see_its_token_once(client, owner):
    client.force_login(with_mfa(owner))
    assert client.get(reverse("open_ams_api:new")).status_code == 200
    answer = client.post(
        reverse("open_ams_api:new"),
        {"name": "Website", "rate_limit": 30, "access_people": "read", "record_scopes": ["current_members"]},
    )
    assert answer.status_code == 200 and "no-store" in answer["Cache-Control"]
    record = ApiClient.objects.get(name="Website")
    assert record.access == {"people": "read"} and record.record_scopes == ["current_members"]
    token = answer.context["token"]
    assert token.encode() in answer.content
    assert service.authenticate(token) == record
    page = client.get(reverse("open_ams_api:client", args=[record.pk]))
    assert token.encode() not in page.content
    assert b"Website" in client.get(reverse("open_ams_api:index")).content


def test_staff_change_and_revoke_a_client(client, owner):
    record, _ = make(owner)
    client.force_login(with_mfa(owner))
    client.post(
        reverse("open_ams_api:client", args=[record.pk]),
        {"name": "Sync", "rate_limit": 10, "access_memberships": "read", "expires_on": "2030-01-01"},
    )
    record.refresh_from_db()
    assert record.access == {"memberships": "read"} and record.rate_limit == 10
    assert record.expires_at == datetime.datetime(2030, 1, 1, tzinfo=datetime.UTC)
    client.post(reverse("open_ams_api:revoke", args=[record.pk]))
    record.refresh_from_db()
    assert record.revoked_at is not None and not record.active


def test_staff_without_the_permission_cannot_make_or_revoke_clients(client, owner):
    record, _ = make(owner)
    client.force_login(with_mfa(make_user("reader", "read_only")))
    client.post(reverse("open_ams_api:new"), {"name": "Sneaky", "rate_limit": 5, "access_people": "read"})
    client.post(reverse("open_ams_api:revoke", args=[record.pk]))
    record.refresh_from_db()
    assert not ApiClient.objects.filter(name="Sneaky").exists() and record.revoked_at is None
