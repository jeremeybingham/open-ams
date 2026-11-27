# SPDX-License-Identifier: AGPL-3.0-or-later
"""Staff MFA and session lengths (D-0078, D-0100)."""

import time
from collections.abc import Callable

from allauth.mfa.models import Authenticator
from django.conf import settings
from django.contrib.auth import logout
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect
from django.urls import reverse

_STARTED = "open_ams_session_started"
_SEEN = "open_ams_session_seen"
_SEEN_EVERY = 60  # seconds between writes of the last-seen time, so a session is not saved on every request


def is_staff_login(user) -> bool:
    """Staff for logins: anyone who can open the staff shell (a role grants it, D-0138), not only `is_staff`."""
    return user.is_staff or user.has_perm("wagtailadmin.access_admin")


def staff_has_mfa(user) -> bool:
    return Authenticator.objects.filter(user=user).exclude(type=Authenticator.Type.RECOVERY_CODES).exists()


class StaffSessionMiddleware:
    """Staff sessions end after OPEN_AMS_STAFF_SESSION_HOURS or OPEN_AMS_STAFF_IDLE_MINUTES without a request;
    member sessions last OPEN_AMS_MEMBER_SESSION_DAYS (SESSION_COOKIE_AGE). Goes after AuthenticationMiddleware."""

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        user = getattr(request, "user", None)
        if user is not None and user.is_authenticated and is_staff_login(user):
            now = int(time.time())
            session = request.session
            started = session.get(_STARTED, now)
            seen = session.get(_SEEN, now)
            if now - started > settings.STAFF_SESSION_SECONDS or now - seen > settings.STAFF_IDLE_SECONDS:
                logout(request)  # the view then sends them to the login page
            else:
                if _STARTED not in session:
                    session[_STARTED] = started
                if _SEEN not in session or now - seen >= _SEEN_EVERY:
                    session[_SEEN] = now
                    session.set_expiry(settings.STAFF_IDLE_SECONDS)
                elif session.get("_session_expiry") != settings.STAFF_IDLE_SECONDS:
                    session.set_expiry(settings.STAFF_IDLE_SECONDS)  # allauth's "remember me" set the member length
        return self.get_response(request)


class StaffMfaMiddleware:
    """A staff user without a second factor (an authenticator app or a passkey) can only set one up or log out.
    Goes after AuthenticationMiddleware."""

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        user = getattr(request, "user", None)
        if (
            user is not None
            and user.is_authenticated
            and is_staff_login(user)
            and not self._allowed(request.path_info)
            and not staff_has_mfa(user)
        ):
            return redirect("mfa_index")
        return self.get_response(request)

    @staticmethod
    def _allowed(path: str) -> bool:
        allowed = (
            reverse("mfa_index"),  # every MFA page sits under it
            reverse("account_logout"),
            reverse("account_reauthenticate"),
            settings.STATIC_URL if settings.STATIC_URL.startswith("/") else "/" + settings.STATIC_URL,
        )
        return path.startswith(allowed)
