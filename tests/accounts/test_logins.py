# SPDX-License-Identifier: AGPL-3.0-or-later
"""Logins (D-0031, D-0078, D-0100, D-0140): the email user model, allauth's mails through open_ams.notifications,
login by code, closed signup, staff MFA and the one login page, lockout, password rules with the breach check, and
session lengths. Addresses and passwords are invented."""

import io
import time
from unittest import mock

import pytest
from allauth.account.models import EmailAddress as LoginAddress
from allauth.mfa.totp.internal.auth import TOTP, generate_totp_secret, hotp_value
from django.conf import settings
from django.contrib.auth.models import Group
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import Client, override_settings
from django.urls import reverse

from open_ams.accounts import adapter as account_adapter
from open_ams.accounts import passwords
from open_ams.accounts.middleware import _SEEN, _STARTED
from open_ams.accounts.models import User
from open_ams.history.models import LoginRecord
from open_ams.notifications.models import Message

pytestmark = pytest.mark.django_db

PASSWORD = "plum orchard by the river"


@pytest.fixture(autouse=True)
def offline_breach_check(monkeypatch):
    """No test reaches the Pwned Passwords service; the tests of the online check stub it."""

    def unreachable(password, **kwargs):
        raise OSError("no network in tests")

    monkeypatch.setattr(passwords, "times_breached", unreachable)


def make_login(email="ada@example.org", *, password=PASSWORD, verified=True, **extra) -> User:
    user = User.objects.create_user(email, password=password, **extra)
    if verified:
        LoginAddress.objects.filter(user=user).update(verified=True)
    return user


def totp_code(secret: str) -> str:
    """The authenticator app's code now, as the six digits a person types (a code may start with 0). Waits out the
    last second of a 30-second window so the code cannot go stale between here and the server's check."""
    if time.time() % 30 > 29:
        time.sleep(30 - time.time() % 30 + 0.05)
    return format(hotp_value(secret, int(time.time()) // 30), "06d")


def test_totp_codes_keep_their_leading_zero():
    """Regression: a test posted the code as a number, so a code starting with 0 lost a digit and CI failed."""
    secret = generate_totp_secret()
    with mock.patch("tests.accounts.test_logins.hotp_value", return_value=42):
        assert totp_code(secret) == "000042"


def last_message(kind: str) -> Message:
    return Message.objects.filter(kind=kind).latest("pk")


# --- the user model ---


def test_users_log_in_by_email_address_which_is_unique_ignoring_case(client):
    make_login("Ada@Example.org")
    assert client.login(email="ada@example.org", password=PASSWORD)
    with pytest.raises(IntegrityError), transaction.atomic():
        User.objects.create_user("ADA@example.org")


def test_a_login_keeps_one_address_record_and_a_staff_change_replaces_it():
    user = User.objects.create_user("ada@example.org")
    assert list(LoginAddress.objects.filter(user=user).values_list("email", "primary", "verified")) == [
        ("ada@example.org", True, False)
    ]
    LoginAddress.objects.create(user=user, email="being-confirmed@example.org")  # a change the person started
    user.email = "ada.new@example.org"
    user.save()
    assert sorted(LoginAddress.objects.filter(user=user).values_list("email", flat=True)) == [
        "ada.new@example.org",
        "being-confirmed@example.org",
    ]
    user.save(update_fields=["last_login"])  # a login touches no address
    assert LoginAddress.objects.filter(user=user).count() == 2


def test_a_login_made_without_a_password_has_an_unusable_one():
    assert not User.objects.create_user("new@example.org").has_usable_password()
    with pytest.raises(ValueError, match="email"):
        User.objects.create_user("")


# --- allauth's mails go through open_ams.notifications ---


def test_login_by_emailed_code_sends_a_secret_message_and_logs_in(client):
    user = make_login(password=None, verified=False)
    response = client.post(reverse("account_request_login_code"), {"email": "ada@example.org"})
    assert response.status_code == 302
    message = last_message("accounts.login_code")
    assert message.to_address == "ada@example.org" and message.topic == "account"
    code = message.merge_data["code"]
    assert code in message.text_body
    response = client.post(reverse("account_confirm_login_code"), {"code": code})
    assert response.status_code == 302
    assert client.session["_auth_user_id"] == str(user.pk)
    assert LoginRecord.objects.filter(user=user, event=LoginRecord.Event.LOGIN).exists()
    assert LoginAddress.objects.get(user=user).verified  # the code proved the address


def test_no_code_or_reset_goes_to_an_address_without_a_login(client):
    client.post(reverse("account_request_login_code"), {"email": "nobody@example.org"})
    client.post(reverse("account_reset_password"), {"email": "nobody@example.org"})
    assert not Message.objects.exists()


def test_a_password_reset_mails_a_secret_link(client):
    make_login()
    client.post(reverse("account_reset_password"), {"email": "ada@example.org"})
    message = last_message("accounts.password_reset")
    assert message.merge_data["reset_url"].startswith("http://testserver/accounts/password/reset/key/")
    assert message.merge_data["reset_url"] in message.text_body


def test_changing_a_password_sends_a_security_notice_and_checks_the_rules(client):
    user = make_login()
    client.force_login(user, backend="django.contrib.auth.backends.ModelBackend")
    url = reverse("account_change_password")
    response = client.post(url, {"oldpassword": PASSWORD, "password1": "too short", "password2": "too short"})
    assert response.status_code == 200 and "at least 12 characters" in response.text
    common = "q1w2e3r4t5y6"  # on Django's common-password list
    response = client.post(url, {"oldpassword": PASSWORD, "password1": common, "password2": common})
    assert "data breach or is commonly used" in response.text
    new = "a quiet heron at dusk"
    response = client.post(url, {"oldpassword": PASSWORD, "password1": new, "password2": new})
    assert response.status_code == 302
    notice = last_message("accounts.security_notice")
    assert notice.merge_data == {"event": "password_changed"}
    assert "Your password was changed." in notice.text_body


def test_an_allauth_mail_with_no_kind_is_refused_not_sent():
    with pytest.raises(LookupError, match="no_such_mail"):
        account_adapter.AccountAdapter().send_mail("account/email/no_such_mail", "ada@example.org", {})


def test_nobody_signs_up_by_themselves(client):
    response = client.post(reverse("account_signup"), {"email": "new@example.org", "password1": PASSWORD})
    assert not User.objects.exists()
    assert "Sign Up Closed" in response.text


# --- lockout ---


@override_settings(ACCOUNT_RATE_LIMITS={"login_failed": "10/m/ip,3/15m/key"})
def test_repeated_failures_lock_the_address_even_for_the_right_password(client):
    make_login()
    for _attempt in range(3):
        client.post(reverse("account_login"), {"login": "ada@example.org", "password": "wrong password here"})
    response = client.post(reverse("account_login"), {"login": "ada@example.org", "password": PASSWORD})
    assert "_auth_user_id" not in client.session
    assert "Too many failed login attempts" in response.text


def test_a_second_sign_in_right_after_a_confirmation_code_says_to_wait_not_that_attempts_failed(client):
    # Regression (#203): the limit on confirmation emails was shown as "Too many failed login attempts".
    make_login(verified=False)
    data = {"login": "ada@example.org", "password": PASSWORD}
    assert client.post(reverse("account_login"), data).status_code == 302
    response = Client().post(reverse("account_login"), data)
    assert "We just sent a confirmation code" in response.text
    assert "Too many failed login attempts" not in response.text


@override_settings(ALLAUTH_TRUSTED_PROXY_COUNT=1, ACCOUNT_RATE_LIMITS={"login": "2/m/ip"})
def test_behind_a_proxy_the_login_limit_counts_each_member_not_the_proxy(client):
    # Regression (#31): behind Caddy every request came from the proxy, so allauth's per-address limit (30 logins a
    # minute) counted the whole site as one client; the load test hit it.
    make_login()

    def log_in(client_address: str) -> bool:
        client.logout()
        client.post(
            reverse("account_login"),
            {"login": "ada@example.org", "password": PASSWORD},
            REMOTE_ADDR="172.18.0.5",  # the proxy
            HTTP_X_FORWARDED_FOR=client_address,
        )
        return "_auth_user_id" in client.session

    assert [log_in(f"192.0.2.{number}") for number in (1, 2, 3, 3, 3)] == [True, True, True, True, False]


# --- staff: MFA and the one login page ---


def test_the_staff_shell_uses_the_one_login_page(client):
    response = client.get("/admin/login/?next=/admin/")
    assert response.status_code == 302 and response.url == reverse("account_login") + "?next=/admin/"
    response = client.get("/admin/")
    assert response.url.startswith(reverse("account_login"))


def test_staff_without_a_second_factor_can_only_set_one_up(client):
    user = make_login(is_staff=True)
    response = client.post(reverse("account_login"), {"login": "ada@example.org", "password": PASSWORD})
    assert response.status_code == 302
    assert client.get("/admin/").url == reverse("mfa_index")
    assert client.get(reverse("mfa_index")).status_code == 200
    assert client.get(reverse("mfa_activate_totp")).url.startswith(reverse("account_reauthenticate"))
    assert client.get(reverse("account_reauthenticate")).status_code == 200
    TOTP.activate(user, generate_totp_secret())
    user.is_superuser = True  # the superuser may open the staff shell
    user.save()
    assert client.get("/admin/").status_code == 200


def test_a_role_that_opens_the_staff_shell_makes_its_holder_staff_for_mfa_and_sessions(client):
    """Regression: the starter roles grant the admin without `is_staff`; their holders must still add MFA."""
    user = make_login()
    user.groups.add(Group.objects.get(role__starter="membership"))
    client.post(reverse("account_login"), {"login": "ada@example.org", "password": PASSWORD})
    assert client.get("/admin/").url == reverse("mfa_index")
    assert client.session.get_expiry_age() == settings.STAFF_IDLE_SECONDS  # not the 14 days "remember me" sets
    TOTP.activate(user, generate_totp_secret())
    assert client.get("/admin/").status_code == 200


def test_staff_with_an_authenticator_app_need_its_code_after_the_password(client):
    user = make_login(is_staff=True)
    secret = generate_totp_secret()
    TOTP.activate(user, secret)
    response = client.post(reverse("account_login"), {"login": "ada@example.org", "password": PASSWORD})
    assert response.url == reverse("mfa_authenticate")
    assert "_auth_user_id" not in client.session
    response = client.post(reverse("mfa_authenticate"), {"code": totp_code(secret)})
    assert client.session["_auth_user_id"] == str(user.pk)
    assert response.url == reverse("wagtailadmin_home")


def test_staff_logging_in_by_code_also_need_their_second_factor(client):
    user = make_login(is_staff=True)
    TOTP.activate(user, generate_totp_secret())
    client.post(reverse("account_request_login_code"), {"email": "ada@example.org"})
    code = last_message("accounts.login_code").merge_data["code"]
    response = client.post(reverse("account_confirm_login_code"), {"code": code})
    assert response.url == reverse("mfa_authenticate")
    assert "_auth_user_id" not in client.session


# --- passwords ---


def test_passwords_need_twelve_characters_and_must_not_be_breached(monkeypatch):
    with pytest.raises(ValidationError, match="at least 12"):
        validate_password("eleven char")
    monkeypatch.setattr(passwords, "times_breached", lambda password, **kw: 3 if password == "breached but long" else 0)
    with pytest.raises(ValidationError, match="data breach"):
        validate_password("breached but long")
    validate_password("plum orchard by the river")


def test_when_the_breach_service_is_unreachable_the_local_list_is_used(caplog):
    with pytest.raises(ValidationError, match="data breach"):
        validate_password("1qaz2wsx3edc")
    assert "unreachable" in caplog.text and "1qaz" not in caplog.text
    validate_password("plum orchard by the river")


@override_settings(PASSWORD_BREACH_CHECK="local")
def test_an_offline_install_uses_only_the_local_list(monkeypatch):
    monkeypatch.setattr(passwords, "times_breached", mock.Mock(side_effect=AssertionError("went online")))
    with pytest.raises(ValidationError, match="data breach"):
        validate_password("q1w2e3r4t5y6")


def test_the_range_api_gets_five_characters_of_the_hash_and_padding_counts_for_nothing(monkeypatch):
    monkeypatch.undo()  # the real function, with the network call stubbed
    # SHA-1 of "plum orchard by the river" starts 2C1C5; the reply lists one suffix with a count, one padded.
    import hashlib

    digest = hashlib.sha1(b"plum orchard by the river").hexdigest().upper()
    seen = {}

    def fake_urlopen(request, timeout):
        seen["url"], seen["padding"] = request.full_url, request.get_header("Add-padding")
        return io.BytesIO(f"{digest[5:]}:42\r\n{'0' * 35}:0\r\n".encode())

    monkeypatch.setattr(passwords.urllib.request, "urlopen", fake_urlopen)
    assert passwords.times_breached("plum orchard by the river") == 42
    assert seen["url"] == passwords.RANGE_API + digest[:5] and seen["padding"] == "true"
    assert passwords.times_breached("another long phrase") == 0


# --- sessions ---


def staff_session(client) -> User:
    user = make_login(is_staff=True, is_superuser=True)  # the superuser may open the staff shell
    TOTP.activate(user, generate_totp_secret())
    client.force_login(user, backend="django.contrib.auth.backends.ModelBackend")
    return user


def age_session(client, **seconds_ago) -> None:
    session = client.session
    now = int(time.time())
    for key, ago in seconds_ago.items():
        session[{"started": _STARTED, "seen": _SEEN}[key]] = now - ago
    session.save()


def test_a_staff_session_ends_after_thirty_idle_minutes(client):
    staff_session(client)
    assert client.get("/admin/").status_code == 200
    age_session(client, seen=29 * 60)
    assert client.get("/admin/").status_code == 200
    age_session(client, seen=31 * 60)
    response = client.get("/admin/")
    assert response.status_code == 302 and response.url.startswith(reverse("account_login"))
    assert LoginRecord.objects.filter(event=LoginRecord.Event.LOGOUT).exists()


def test_a_staff_session_ends_after_eight_hours_however_busy(client):
    staff_session(client)
    age_session(client, started=8 * 3600 + 60, seen=10)
    assert client.get("/admin/").status_code == 302


def test_a_staff_session_cookie_lasts_only_the_idle_time_and_members_keep_two_weeks(client):
    staff_session(client)
    client.get("/admin/")
    assert client.session.get_expiry_age() == 30 * 60
    client.logout()
    member = make_login("bea@example.org")
    client.post(reverse("account_login"), {"login": member.email, "password": PASSWORD})
    assert client.session["_auth_user_id"] == str(member.pk)
    assert client.session.get_expiry_age() == 14 * 86400


def test_passwords_are_hashed_with_argon2_and_older_hashes_upgrade_at_login(client):
    # #31 (D-0150): PBKDF2 took 630 ms a login on the minimum server.
    from django.contrib.auth.hashers import make_password

    user = make_login()
    assert user.password.startswith("argon2$")
    User.objects.filter(pk=user.pk).update(password=make_password(PASSWORD, hasher="pbkdf2_sha256"))
    client.post(reverse("account_login"), {"login": "ada@example.org", "password": PASSWORD})
    assert "_auth_user_id" in client.session
    user.refresh_from_db()
    assert user.password.startswith("argon2$")


def test_staff_without_a_member_record_land_in_the_staff_shell_after_setting_up_a_second_factor(client):
    """Regression (#120): after the second factor is set up, allauth sends the login to the portal, where staff with
    no member record saw "No member record" on every page."""
    user = make_login(is_staff=True, is_superuser=True)
    client.post(reverse("account_login"), {"login": "ada@example.org", "password": PASSWORD})
    client.post(reverse("account_reauthenticate"), {"password": PASSWORD})
    page = client.get(reverse("mfa_activate_totp"))
    assert page.status_code == 200
    secret = page.context["form"].secret
    done = client.post(reverse("mfa_activate_totp"), {"code": totp_code(secret)}, follow=True)
    assert user.authenticator_set.exists()
    landed = client.get(reverse("portal:home"))  # where the setup ends up sending the login
    assert landed.status_code == 302 and landed.url == reverse("wagtailadmin_home")
    assert done.status_code == 200
    for name in (
        "portal:profile",
        "memberships_portal:apply_list",
        "documents_portal:list",
        "requirements_portal:requirement_list",
        "requirements_portal:evidence_list",
    ):
        assert client.get(reverse(name)).url == reverse("wagtailadmin_home"), name
