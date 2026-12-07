# SPDX-License-Identifier: AGPL-3.0-or-later
"""Portal invitations (#183, D-0201): staff invite a person, the link sets a password or skips it, expiry and resend,
a staff login stays out of reach of the disable button. Names and addresses are invented."""

import datetime
import re

import pytest
from django.core import mail
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone

from open_ams.accounts import invitations
from open_ams.accounts.models import Invitation, User
from open_ams.people.models import ContactType, EmailAddress, Person
from tests.helpers import with_mfa
from tests.memberships.test_memberships import make_user

pytestmark = pytest.mark.django_db

BASE = "https://ams.example.org"
PASSWORD = "plum orchard by the river"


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
def clerk():
    return make_user("clerk", "executive")


def token_sent() -> str:
    from open_ams.notifications.models import Message
    from open_ams.notifications.service import deliver

    for message in Message.objects.filter(kind="accounts.invitation", status=Message.Status.QUEUED):
        deliver(message.pk)
    match = re.search(r"/invite/([\w-]+)/", mail.outbox[-1].body)
    assert match, mail.outbox[-1].body
    return match.group(1)


def test_an_invitation_is_mailed_and_the_link_sets_a_password(client, ada, clerk):
    from open_ams.permissions import staff

    invitation = invitations.invite(ada, by=staff(clerk), base_url=BASE)
    token = token_sent()
    assert mail.outbox[-1].to == ["ada@example.org"]
    assert invitation.token_hash and token not in invitation.token_hash  # only the hash is stored
    url = reverse("accounts:invitation", args=[token])
    assert client.get(url).status_code == 200
    assert client.get(url).status_code == 200  # opening the link (a mail scanner) does not use it up
    answer = client.post(url, {"password1": PASSWORD, "password2": PASSWORD})
    assert answer.status_code == 302
    ada.refresh_from_db()
    assert ada.account.check_password(PASSWORD)
    assert ada.account.emailaddress_set.filter(verified=True, email="ada@example.org").exists()
    assert client.post(url, {"password1": PASSWORD, "password2": PASSWORD}).status_code == 410  # used once


def test_skipping_the_password_leaves_a_login_for_codes(client, ada, clerk):
    from open_ams.permissions import staff

    invitations.invite(ada, by=staff(clerk), base_url=BASE)
    answer = client.post(reverse("accounts:invitation", args=[token_sent()]), {"skip": "1"})
    assert answer.status_code == 302
    ada.refresh_from_db()
    assert not ada.account.has_usable_password()


def test_a_resend_replaces_the_old_link_and_an_old_one_expires(client, ada, clerk):
    from open_ams.permissions import staff

    invitations.invite(ada, by=staff(clerk), base_url=BASE)
    first = token_sent()
    invitations.invite(ada, by=staff(clerk), base_url=BASE)
    assert Invitation.objects.filter(person=ada).count() == 1
    assert client.get(reverse("accounts:invitation", args=[first])).status_code == 410
    Invitation.objects.update(expires_at=timezone.now() - datetime.timedelta(minutes=1))
    assert client.get(reverse("accounts:invitation", args=[token_sent()])).status_code == 410


def test_someone_with_a_login_is_not_invited_again(ada, clerk):
    from open_ams.permissions import staff

    invitations.create_login(ada, "ada@example.org")
    with pytest.raises(ValidationError):
        invitations.invite(ada, by=staff(clerk), base_url=BASE)


def test_a_person_without_an_email_cannot_be_invited(clerk):
    from open_ams.permissions import staff

    nobody = Person.objects.create(given_name="Bo", family_name="Hale")
    with pytest.raises(ValidationError):
        invitations.invite(nobody, by=staff(clerk), base_url=BASE)


def test_inviting_needs_the_permission(ada):
    from open_ams.permissions import staff

    reader = make_user("plain")
    with pytest.raises(PermissionDenied):
        invitations.invite(ada, by=staff(reader), base_url=BASE)


def test_staff_screen_invites_and_disables(client, ada, clerk):
    User.objects.filter(pk=clerk.pk).update(is_staff=True)
    client.force_login(with_mfa(User.objects.get(pk=clerk.pk)))
    with override_settings(WAGTAILADMIN_BASE_URL=BASE):
        answer = client.post(reverse("open_ams_accounts:invite", args=[ada.pk]))
    assert answer.status_code == 302 and token_sent()
    invitations.create_login(ada, "ada@example.org")
    ada.refresh_from_db()
    assert client.post(reverse("open_ams_accounts:disable", args=[ada.pk])).status_code == 302
    ada.account.refresh_from_db()
    assert not ada.account.is_active
    client.post(reverse("open_ams_accounts:enable", args=[ada.pk]))
    ada.account.refresh_from_db()
    assert ada.account.is_active


def test_a_staff_login_cannot_be_disabled_from_the_person_page(ada, clerk):
    from open_ams.permissions import staff

    User.objects.filter(pk=clerk.pk).update(is_staff=True)
    ada.account = User.objects.get(pk=clerk.pk)
    ada.save()
    with pytest.raises(PermissionDenied):
        invitations.disable(ada, by=staff(clerk))
    assert User.objects.get(pk=clerk.pk).is_active


def test_the_login_panel_ends_the_last_sign_in_with_one_full_stop(client, ada, clerk):
    """The time format ends in "p.m.", so the line ends with the time, not another full stop (#213)."""
    invitations.create_login(ada, "ada@example.org")
    ada.refresh_from_db()
    User.objects.filter(pk=ada.account.pk).update(last_login=timezone.now())
    User.objects.filter(pk=clerk.pk).update(is_staff=True)
    client.force_login(with_mfa(User.objects.get(pk=clerk.pk)))
    page = client.get(reverse("open_ams_people:member", args=[ada.pk])).text
    assert "Last signed in: " in page and ".." not in page.split("Last signed in: ", 1)[1].split("<", 1)[0]
