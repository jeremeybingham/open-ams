# SPDX-License-Identifier: AGPL-3.0-or-later
"""Applications started or submitted by staff, online signup for newcomers, and the API calls (#183, D-0201).
Names and addresses are invented."""

import re

import pytest
from django.core import mail
from django.core.cache import cache
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import override_settings
from django.urls import reverse

from open_ams.accounts.models import User
from open_ams.memberships import applications
from open_ams.memberships.models import Application, ApplicationDraft, ApplicationQuestion, MembershipType, Status
from open_ams.notifications.models import Message
from open_ams.notifications.service import deliver
from open_ams.people.models import ContactType, EmailAddress, Person
from open_ams.permissions import staff
from tests.api.test_api import make
from tests.api.test_api_writes import send
from tests.memberships.test_lifecycle import here  # noqa: F401 (fixture)
from tests.memberships.test_memberships import make_user

pytestmark = pytest.mark.django_db

BASE = "https://ams.example.org"


@pytest.fixture
def ada() -> Person:
    person = Person.objects.create(given_name="Ada", family_name="Quill")
    EmailAddress.objects.create(
        person=person,
        email="ada@example.org",
        type=ContactType.objects.get(kind="email", code="home"),
        is_preferred=True,
    )
    return person


@pytest.fixture
def associate() -> MembershipType:
    mtype = MembershipType.objects.create(code="associate", label="Associate", applications_open=True)
    ApplicationQuestion.objects.create(membership_type=mtype, key="firm", label="Your firm")
    return mtype


@pytest.fixture
def clerk():
    return make_user("clerk", "executive")


def mail_for(kind: str) -> str:
    for message in Message.objects.filter(kind=kind, status=Message.Status.QUEUED):
        deliver(message.pk)
    return mail.outbox[-1].body


# --- applications started or submitted by staff ---


def test_a_started_application_invites_a_person_without_a_login(here, ada, associate, clerk):  # noqa: F811
    draft = applications.start(ada, associate, by=staff(clerk), base_url=BASE, answers={"firm": "Example Realty"})
    assert draft.answers == {"firm": "Example Realty"} and draft.started_by == clerk
    body = mail_for("accounts.invitation")
    assert "Associate" in body and "/invite/" in body
    assert not Application.objects.exists()  # nothing is submitted until the person sends it


def test_a_started_application_tells_a_person_who_has_a_login(here, ada, associate, clerk):  # noqa: F811
    from open_ams.accounts import invitations

    invitations.create_login(ada, "ada@example.org")
    ada.refresh_from_db()
    applications.start(ada, associate, by=staff(clerk), base_url=BASE)
    assert "/apply/associate" in mail_for("memberships.application_started") or "associate" in mail.outbox[-1].body
    assert not Message.objects.filter(kind="accounts.invitation").exists()


def test_a_started_application_refuses_a_closed_type_and_an_unreachable_person(here, ada, associate, clerk):  # noqa: F811
    closed = MembershipType.objects.create(code="closed", label="Closed")
    with pytest.raises(ValidationError):
        applications.start(ada, closed, by=staff(clerk), base_url=BASE)
    nobody = Person.objects.create(given_name="Bo", family_name="Hale")
    with pytest.raises(ValidationError):
        applications.start(nobody, associate, by=staff(clerk), base_url=BASE)
    with pytest.raises(PermissionDenied):
        applications.start(ada, associate, by=staff(make_user("plain")), base_url=BASE)


def test_staff_submit_for_a_person_and_it_is_recorded(here, ada, associate, clerk):  # noqa: F811
    application = applications.submit_for(ada, associate, by=staff(clerk), answers={"firm": "Example Realty"})
    assert application.submitted_by == clerk
    assert application.membership.status == Status.APPLIED
    paper = MembershipType.objects.create(code="paper", label="Paper form")  # not open online
    assert applications.submit_for(ada, paper, by=staff(clerk)).membership.type == paper
    with pytest.raises(ValidationError):  # the same answer checks apply
        applications.submit_for(Person.objects.create(given_name="Cy", family_name="Dunn"), associate, by=staff(clerk))


# --- online signup ---


def join_post(client, **extra):
    return client.post(
        reverse("memberships_join:start", args=["associate"]),
        {"given_name": "Cora", "family_name": "Vance", "email": "cora@example.org", **extra},
    )


def test_a_newcomer_signs_up_confirms_the_code_and_lands_in_the_application(client, here, associate):  # noqa: F811
    cache.clear()
    assert join_post(client).status_code == 302
    assert not Person.objects.exists()  # nothing is stored until the code is right
    digits = re.search(r"\b(\d{6})\b", mail_for("accounts.signup_code")).group(1)
    confirm = reverse("memberships_join:confirm", args=["associate"])
    assert client.post(confirm, {"code": "000000" if digits != "000000" else "111111"}).status_code == 200
    answer = client.post(confirm, {"code": digits})
    assert (answer.status_code == 302 and answer["Location"].endswith("/apply/associate/")) or "associate" in answer[
        "Location"
    ]
    person = Person.objects.get()
    assert (
        person.account.email == "cora@example.org"
        and EmailAddress.objects.filter(person=person, email="cora@example.org", is_preferred=True).exists()
    )
    assert client.get(answer["Location"]).status_code == 200  # signed in


def test_the_signup_robot_trap_and_limits(client, here, associate):  # noqa: F811
    cache.clear()
    join_post(client, **{"website-url": "http://spam.example"})
    assert not Message.objects.exists()
    for _attempt in range(5):
        join_post(client)
    assert join_post(client).status_code == 429


def test_signup_is_not_offered_for_a_closed_type_and_general_signup_stays_closed(client, here):  # noqa: F811
    MembershipType.objects.create(code="closed", label="Closed")
    assert client.get(reverse("memberships_join:start", args=["closed"])).status_code == 404
    client.post(reverse("account_signup"), {"email": "new@example.org", "password1": "plum orchard by the river"})
    assert not User.objects.filter(email="new@example.org").exists()


def test_a_signup_matching_a_person_is_flagged_not_merged(client, here, associate):  # noqa: F811
    from open_ams.people.models import DuplicatePair

    cache.clear()
    old = Person.objects.create(given_name="Cora", family_name="Vance")
    EmailAddress.objects.create(
        person=old, email="cora@example.org", type=ContactType.objects.get(kind="email", code="home")
    )
    join_post(client)
    digits = re.search(r"\b(\d{6})\b", mail_for("accounts.signup_code")).group(1)
    client.post(reverse("memberships_join:confirm", args=["associate"]), {"code": digits})
    assert Person.objects.count() == 2
    assert DuplicatePair.objects.exists()


# --- the API ---


def test_the_api_invites_and_starts_and_submits(client, here, ada, associate, clerk):  # noqa: F811
    _record, auth = make(clerk, access={"people": "write", "memberships": "write"})
    with override_settings(WAGTAILADMIN_BASE_URL=BASE):
        answer = send(client, "post", f"/api/v1/people/{ada.uuid}/invitation/", **auth)
        assert answer.status_code == 201 and answer.json()["sent_to"] == "ada@example.org"
        body = {"person": str(ada.uuid), "type": "associate", "answers": {"firm": "Example Realty"}}
        answer = send(client, "post", "/api/v1/applications/", body, **auth)
        assert answer.status_code == 201 and answer.json()["state"] == "started"
        assert ApplicationDraft.objects.filter(person=ada).exists()
        answer = send(client, "post", "/api/v1/applications/", {**body, "submit": True}, **auth)
        assert answer.status_code == 201 and answer.json()["state"] == "submitted"
        assert Application.objects.get(person=ada).answers == {"firm": "Example Realty"}
        answer = send(client, "post", "/api/v1/applications/", {**body, "submit": True}, **auth)
        assert answer.status_code == 422  # already applied
        answer = send(client, "post", "/api/v1/applications/", {**body, "type": "nope"}, **auth)
        assert answer.status_code == 422


def test_the_api_needs_write_access(client, ada, clerk):
    _record, auth = make(clerk, access={"people": "read", "memberships": "read"})
    assert send(client, "post", f"/api/v1/people/{ada.uuid}/invitation/", **auth).status_code == 403
    body = {"person": str(ada.uuid), "type": "associate"}
    assert send(client, "post", "/api/v1/applications/", body, **auth).status_code == 403


# --- the staff screens, the bulk action and the portal draft ---


def staff_client(client, clerk):
    from tests.helpers import with_mfa

    User.objects.filter(pk=clerk.pk).update(is_staff=True)
    client.force_login(with_mfa(User.objects.get(pk=clerk.pk)))


def test_the_staff_screens_start_and_submit(client, here, ada, associate, clerk):  # noqa: F811
    staff_client(client, clerk)
    pick = reverse("open_ams_memberships:application_type", args=[ada.pk])
    answer = client.post(pick, {"type": associate.pk})
    assert answer.status_code == 302
    url = reverse("open_ams_memberships:application_start", args=[ada.pk, "associate"])
    assert client.get(url).status_code == 200
    with override_settings(WAGTAILADMIN_BASE_URL=BASE):
        answer = client.post(url, {"application-mode": "start", "application-answer__firm": "Example Realty"})
        assert answer.status_code == 302, answer.context["form"].errors
        assert ApplicationDraft.objects.get(person=ada).answers == {"firm": "Example Realty"}
        assert (
            client.post(url, {"application-mode": "submit", "application-answer__firm": "Example Realty"}).status_code
            == 302
        )
    assert Application.objects.get(person=ada).submitted_by.pk == clerk.pk


def test_the_person_page_shows_the_login_and_the_actions(client, here, ada, associate, clerk):  # noqa: F811
    staff_client(client, clerk)
    page = client.get(reverse("open_ams_people:member", args=[ada.pk])).text
    assert reverse("open_ams_accounts:invite", args=[ada.pk]) in page
    assert reverse("open_ams_memberships:application_type", args=[ada.pk]) in page


def test_the_bulk_action_invites_only_people_without_a_login(here, ada, clerk):  # noqa: F811
    from open_ams.lists import actions

    other = Person.objects.create(given_name="Bo", family_name="Hale")  # no address: skipped
    with override_settings(WAGTAILADMIN_BASE_URL=BASE):
        result = actions.run(actions.get_action("invite"), Person.objects.all(), {}, by=clerk, subject=staff(clerk))
    assert result.changed == 1 and other.invitations.count() == 0 and ada.invitations.count() == 1


def test_the_portal_form_starts_from_what_staff_entered(client, here, ada, associate, clerk):  # noqa: F811
    from open_ams.accounts import invitations

    applications.start(ada, associate, by=staff(clerk), base_url=BASE, answers={"firm": "Example Realty"})
    invitations.create_login(ada, "ada@example.org")
    ada.refresh_from_db()
    client.force_login(ada.account)
    page = client.get(reverse("memberships_portal:apply", args=["associate"]))
    assert page.status_code == 200 and "Example Realty" in page.text
    answer = client.post(
        reverse("memberships_portal:apply", args=["associate"]), {"application-answer__firm": "Example Realty"}
    )
    assert answer.status_code == 302, answer.context["form"].errors
    assert Application.objects.get(person=ada).submitted_by is None
    assert not ApplicationDraft.objects.filter(person=ada).exists()  # the draft is gone once it is sent
