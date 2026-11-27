# SPDX-License-Identifier: AGPL-3.0-or-later
"""Start the staff session clock at login (see middleware.StaffSessionMiddleware)."""

import time
from typing import Any

from django.conf import settings
from django.contrib.auth.signals import user_logged_in
from django.db.models.signals import post_save
from django.dispatch import receiver

from open_ams.accounts.middleware import _SEEN, _STARTED, is_staff_login


@receiver(user_logged_in, dispatch_uid="accounts-session-clock")
def start_session_clock(sender: Any, request: Any, user: Any, **kwargs: Any) -> None:
    if request is not None and hasattr(request, "session"):
        now = int(time.time())
        request.session[_STARTED] = now
        request.session[_SEEN] = now
        if is_staff_login(user):
            request.session.set_expiry(settings.STAFF_IDLE_SECONDS)


@receiver(post_save, sender=settings.AUTH_USER_MODEL, dispatch_uid="accounts-login-address")
def keep_login_address(sender: Any, instance: Any, raw: bool = False, update_fields: Any = None, **kwargs: Any) -> None:
    """allauth's address record for the login's email, so a login code or password reset confirms the address. When
    staff change the email, the old primary address goes, so codes no longer reach it; an address a person is still
    confirming (not primary) stays."""
    if raw or (update_fields is not None and "email" not in update_fields):
        return
    from allauth.account.models import EmailAddress

    addresses = EmailAddress.objects.filter(user=instance)
    addresses.filter(primary=True).exclude(email__iexact=instance.email).delete()
    if not addresses.filter(email__iexact=instance.email).exists():
        EmailAddress.objects.create(
            user=instance, email=instance.email, primary=not addresses.filter(primary=True).exists(), verified=False
        )
