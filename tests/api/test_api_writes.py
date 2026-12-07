# SPDX-License-Identifier: AGPL-3.0-or-later
"""Writing through the API (#181, D-0172): people, organizations and their contact points, through the client's
access level, record scopes and the field policy; organizations read. Names and addresses are invented."""

import pytest

from open_ams.history import events_for
from open_ams.people.models import EmailAddress, Organization, Person, Phone
from tests.api.test_api import make
from tests.memberships.test_memberships import make_user

pytestmark = pytest.mark.django_db

WRITE = {"people": "write"}


@pytest.fixture
def owner():
    return make_user("clerk", "executive")


@pytest.fixture
def ada() -> Person:
    return Person.objects.create(given_name="Ada", family_name="Quill")


def send(client, method: str, url: str, body: dict | None = None, **auth):
    return getattr(client, method)(url, body, content_type="application/json", **auth)


def test_a_read_only_client_may_not_write(client, owner, ada):
    _record, auth = make(owner, access={"people": "read"})
    answer = send(client, "post", "/api/v1/people/", {"given_name": "Cora", "family_name": "Vance"}, **auth)
    assert answer.status_code == 403
    answer = send(client, "patch", f"/api/v1/people/{ada.uuid}/", {"given_name": "Ida"}, **auth)
    assert answer.status_code == 403
    assert Person.objects.count() == 1 and Person.objects.get().given_name == "Ada"


def test_add_and_change_a_person(client, owner, ada):
    record, auth = make(owner, access=WRITE)
    answer = send(client, "post", "/api/v1/people/", {"given_name": "Cora", "family_name": "Vance"}, **auth)
    assert answer.status_code == 201, answer.content
    body = answer.json()
    assert body["given_name"] == "Cora" and body["uuid"]
    person = Person.objects.get(uuid=body["uuid"])
    assert events_for(person).first().pgh_context["api_client"] == record.pk
    answer = send(client, "patch", f"/api/v1/people/{person.uuid}/", {"preferred_name": "Cor"}, **auth)
    assert answer.status_code == 200 and answer.json()["preferred_name"] == "Cor"
    assert Person.objects.get(pk=person.pk).family_name == "Vance"  # untouched


def test_fields_closed_to_tokens_are_refused_by_name(client, owner, ada):
    _record, auth = make(owner, access=WRITE)
    answer = send(client, "patch", f"/api/v1/people/{ada.uuid}/", {"birth_date": "1990-01-01"}, **auth)
    assert answer.status_code == 403
    assert answer.json()["fields"] == ["birth_date"]
    assert Person.objects.get(pk=ada.pk).birth_date is None


def test_invalid_values_are_422(client, owner, ada):
    _record, auth = make(owner, access=WRITE)
    answer = send(client, "patch", f"/api/v1/people/{ada.uuid}/", {"given_name": "", "family_name": ""}, **auth)
    assert answer.status_code == 422 and answer.json()["detail"]


def test_a_scoped_client_writes_only_within_its_scope(client, owner, ada):
    _record, auth = make(owner, access=WRITE, record_scopes=["no_such_scope"])
    answer = send(client, "patch", f"/api/v1/people/{ada.uuid}/", {"given_name": "Ida"}, **auth)
    assert answer.status_code == 404


def test_contact_points_add_change_and_remove(client, owner, ada):
    _record, auth = make(owner, access=WRITE)
    url = f"/api/v1/people/{ada.uuid}/email_addresses/"
    answer = send(client, "post", url, {"email": "ada@example.org", "type": "home", "is_preferred": True}, **auth)
    assert answer.status_code == 201, answer.content
    row = answer.json()
    assert row["email"] == "ada@example.org" and row["type"] == "home" and row["uuid"]
    person = client.get(f"/api/v1/people/{ada.uuid}/", **auth).json()
    assert person["email_addresses"][0]["uuid"] == row["uuid"]
    answer = send(client, "patch", f"{url}{row['uuid']}/", {"email": "ada@example.net"}, **auth)
    assert answer.status_code == 200 and EmailAddress.objects.get().email == "ada@example.net"
    answer = send(client, "post", url, {"email": "x@example.org", "type": "no_such_type"}, **auth)
    assert answer.status_code == 422
    answer = client.delete(f"{url}{row['uuid']}/", **auth)
    assert answer.status_code == 204 and not EmailAddress.objects.exists()


def test_a_contact_point_is_found_only_under_its_owner(client, owner, ada):
    _record, auth = make(owner, access=WRITE)
    other = Person.objects.create(given_name="Ben", family_name="Rook")
    url = f"/api/v1/people/{ada.uuid}/phones/"
    row = send(client, "post", url, {"number": "555-0100", "type": "mobile"}, **auth).json()
    answer = send(client, "patch", f"/api/v1/people/{other.uuid}/phones/{row['uuid']}/", {"number": "1"}, **auth)
    assert answer.status_code == 404 and Phone.objects.get().number == "555-0100"


def test_organizations_read_add_and_change(client, owner):
    _record, auth = make(owner, access=WRITE)
    answer = send(client, "post", "/api/v1/organizations/", {"name": "Quill Realty", "kind": "company"}, **auth)
    assert answer.status_code == 201, answer.content
    firm = answer.json()["uuid"]
    body = {"name": "Quill North", "kind": "office", "parent": firm}
    answer = send(client, "post", "/api/v1/organizations/", body, **auth)
    assert answer.status_code == 201 and answer.json()["parent"] == firm
    branch = answer.json()["uuid"]
    answer = send(client, "patch", f"/api/v1/organizations/{branch}/", {"name": "Quill Uptown"}, **auth)
    assert answer.status_code == 200 and Organization.objects.get(uuid=branch).name == "Quill Uptown"
    answer = send(client, "patch", f"/api/v1/organizations/{branch}/", {"parent": str(Person().uuid)}, **auth)
    assert answer.status_code == 422
    listed = client.get("/api/v1/organizations/", **auth).json()
    assert listed["count"] == 2
    one = client.get(f"/api/v1/organizations/{firm}/", **auth).json()
    assert one["name"] == "Quill Realty" and one["kind"] == "company"
    answer = send(client, "patch", f"/api/v1/organizations/{firm}/", {"website": "https://quill.example.org"}, **auth)
    assert answer.status_code == 200 and answer.json()["website"] == "https://quill.example.org"
    answer = send(client, "patch", f"/api/v1/organizations/{firm}/", {"website": "not an address"}, **auth)
    assert answer.status_code == 422
    url = f"/api/v1/organizations/{firm}/addresses/"
    answer = send(client, "post", url, {"line1": "1 Main St", "locality": "Springfield", "type": "business"}, **auth)
    assert answer.status_code == 201, answer.content
    assert client.get(f"/api/v1/organizations/{firm}/", **auth).json()["addresses"][0]["line1"] == "1 Main St"


def test_a_read_client_reads_organizations(client, owner):
    Organization.objects.create(name="Quill Realty")
    _record, auth = make(owner, access={"people": "read"})
    assert client.get("/api/v1/organizations/", **auth).json()["count"] == 1
    _record, auth = make(owner, name="Other", access={"memberships": "read"})
    assert client.get("/api/v1/organizations/", **auth).status_code == 403


# --- memberships and terms (#182) ---


@pytest.fixture
def here():
    from django.test import override_settings

    association = Organization.objects.create(name="Riverbend Area Association", kind=Organization.Kind.ASSOCIATION)
    with override_settings(ASSOCIATION_UUID=association.uuid):
        yield association


@pytest.fixture
def regular():
    from open_ams.memberships.models import MembershipType, TermRule

    return MembershipType.objects.create(code="regular", label="Regular", term_rule=TermRule.ANNIVERSARY)


MEMBERSHIPS = {"memberships": "write"}


def test_add_a_membership_and_a_term(client, owner, ada, here, regular):
    record, auth = make(owner, access={**MEMBERSHIPS, "people": "read"})  # people: to see the holder
    body = {"person": str(ada.uuid), "type": "regular", "joined_on": "2026-03-05"}
    answer = send(client, "post", "/api/v1/memberships/", body, **auth)
    assert answer.status_code == 201, answer.content
    created = answer.json()
    assert (created["status"], created["term_end"], created["person"]) == ("active", "2027-03-04", str(ada.uuid))
    url = f"/api/v1/memberships/{created['uuid']}/terms/"
    answer = send(client, "post", url, {}, **auth)
    assert answer.status_code == 201, answer.content
    assert answer.json() | {"created_at": None} == {
        "start_date": "2027-03-05",
        "end_date": "2028-03-04",
        "granted": "renewal",
        "note": "",
        "created_at": None,
    }
    terms = client.get(url, **auth).json()
    assert [t["granted"] for t in terms] == ["join", "renewal"]
    membership = ada.memberships.get()
    assert events_for(membership).first().pgh_context["api_client"] == record.pk


def test_a_failed_check_is_422_until_a_note_is_sent(client, owner, ada, here, regular):
    from open_ams.memberships.models import EligibilityRule

    EligibilityRule.objects.create(membership_type=regular, check_key="minimum_age", number=18)  # no birth date
    _record, auth = make(owner, access=MEMBERSHIPS)
    body = {"person": str(ada.uuid), "type": "regular", "joined_on": "2026-03-05"}
    answer = send(client, "post", "/api/v1/memberships/", body, **auth)
    assert answer.status_code == 422 and answer.json()["detail"]["eligibility"]
    answer = send(client, "post", "/api/v1/memberships/", {**body, "note": "Age checked on paper."}, **auth)
    assert answer.status_code == 201
    assert ada.memberships.get().terms.get().note == "Age checked on paper."


def test_membership_writes_need_the_write_level_and_a_valid_body(client, owner, ada, here, regular):
    _record, auth = make(owner, access={"memberships": "read", "people": "write"})
    body = {"person": str(ada.uuid), "type": "regular", "joined_on": "2026-03-05"}
    assert send(client, "post", "/api/v1/memberships/", body, **auth).status_code == 403
    _record, auth = make(owner, access=MEMBERSHIPS, name="second")
    assert send(client, "post", "/api/v1/memberships/", {**body, "status": "lapsed"}, **auth).status_code == 422
    assert send(client, "post", "/api/v1/memberships/", {**body, "type": "nope"}, **auth).status_code == 422
    assert (
        send(client, "post", "/api/v1/memberships/", {"type": "regular", "joined_on": "2026-03-05"}, **auth).status_code
        == 422
    )
    assert not ada.memberships.exists()


# --- findings of the second walkthrough (#213) ---


def test_a_wrong_code_is_answered_with_the_valid_ones(client, owner, ada, here, regular):
    from open_ams.people.models import ContactType

    ContactType.objects.filter(kind="phone", code="pager").update(active=False)  # inactive codes are not offered
    office = Organization.objects.create(name="Quill Realty", kind=Organization.Kind.OFFICE)
    _record, auth = make(owner, access={"people": "write", **MEMBERSHIPS})
    url = f"/api/v1/organizations/{office.uuid}/phones/"
    answer = send(client, "post", url, {"number": "+1 555 0100", "type": "work"}, **auth)
    assert answer.status_code == 422
    (message,) = answer.json()["detail"]["type"]
    codes = sorted(ContactType.objects.filter(kind="phone", active=True).values_list("code", flat=True))
    assert "business" in codes and message.endswith(f"Valid codes: {', '.join(codes)}.")
    body = {"person": str(ada.uuid), "type": "nope", "joined_on": "2026-03-05"}
    answer = send(client, "post", "/api/v1/memberships/", body, **auth)
    assert answer.json()["detail"]["type"] == ["There is no membership type with this code. Valid codes: regular."]


def test_the_history_tab_names_the_api_client(client, owner, ada):
    from django.urls import reverse

    from tests.helpers import with_mfa

    _record, auth = make(owner, name="Website sync", access=WRITE)
    assert send(client, "patch", f"/api/v1/people/{ada.uuid}/", {"preferred_name": "Addie"}, **auth).status_code == 200
    from django.contrib.auth import get_user_model

    get_user_model().objects.filter(pk=owner.pk).update(is_staff=True, first_name="Rosa", last_name="Lind")
    client.force_login(with_mfa(get_user_model().objects.get(pk=owner.pk)))
    page = client.get(reverse("open_ams_people:member", args=[ada.pk])).text
    assert "Website sync (API client)" in page
