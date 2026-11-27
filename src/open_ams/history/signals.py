# SPDX-License-Identifier: AGPL-3.0-or-later
"""Login, logout and failed-login records. Nothing about them is written to the log (D-0099)."""

from typing import Any

from django.contrib.auth import get_user_model
from django.contrib.auth.signals import user_logged_in, user_logged_out, user_login_failed
from django.dispatch import receiver

from open_ams.history.models import LoginRecord


def _request_details(request: Any) -> dict[str, Any]:
    if request is None:
        return {}
    # REMOTE_ADDR is the direct peer; behind a proxy it is the proxy until the deployment work (#28) trusts its header.
    return {
        "ip_address": request.META.get("REMOTE_ADDR") or None,
        "user_agent": request.META.get("HTTP_USER_AGENT", "")[:300],
    }


@receiver(user_logged_in, dispatch_uid="history-login")
def record_login(sender: Any, request: Any, user: Any, **kwargs: Any) -> None:
    LoginRecord.objects.create(event=LoginRecord.Event.LOGIN, user=user, **_request_details(request))


@receiver(user_logged_out, dispatch_uid="history-logout")
def record_logout(sender: Any, request: Any, user: Any, **kwargs: Any) -> None:
    LoginRecord.objects.create(event=LoginRecord.Event.LOGOUT, user=user, **_request_details(request))


@receiver(user_login_failed, dispatch_uid="history-login-failed")
def record_failed_login(sender: Any, credentials: dict, request: Any = None, **kwargs: Any) -> None:
    model = get_user_model()
    name = credentials.get(model.USERNAME_FIELD)
    user = model._default_manager.filter(**{model.USERNAME_FIELD: name}).first() if name else None
    LoginRecord.objects.create(event=LoginRecord.Event.FAILED, user=user, **_request_details(request))
