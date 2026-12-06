# SPDX-License-Identifier: AGPL-3.0-or-later
"""django-allauth's adapter for open-ams (D-0078): every message goes through open_ams.notifications (D-0062), nobody
signs up by themselves (staff and imports create logins), and staff land in the staff shell."""

from typing import Any

from allauth.account.adapter import DefaultAccountAdapter
from django.conf import settings
from django.http import HttpRequest
from django.urls import reverse

from open_ams import notifications
from open_ams.accounts.middleware import is_staff_login
from open_ams.accounts.notifications import NOTICE_EVENTS

# allauth's mails that carry a secret, by template name: our message kind and where each merge field comes from.
SECRET_MAILS = {
    "account/email/login_code": ("accounts.login_code", {"code": "code"}),
    "account/email/password_reset_key": ("accounts.password_reset", {"reset_url": "password_reset_url"}),
    "account/email/email_confirmation": ("accounts.email_confirmation", {"code": "code"}),
    "account/email/email_confirmation_signup": ("accounts.email_confirmation", {"code": "code"}),
}


class AccountAdapter(DefaultAccountAdapter):
    def send_mail(self, template_prefix: str, email: str, context: dict[str, Any]) -> None:
        if template_prefix in SECRET_MAILS:
            kind, fields = SECRET_MAILS[template_prefix]
            data = {name: context[key] for name, key in fields.items()}
        else:
            event = template_prefix.rsplit("/", 1)[-1]
            if event not in NOTICE_EVENTS:  # a mail allauth added in a new release: map it before it is sent
                raise LookupError(f"No message kind for allauth mail {template_prefix!r}")
            kind, data = "accounts.security_notice", {"event": event}
        notifications.send(kind, to=email, data=data)

    def is_open_for_signup(self, request: HttpRequest) -> bool:
        return False  # staff, imports and invitations make logins (D-0031, D-0201); joining online goes through /join/

    def get_login_redirect_url(self, request: HttpRequest) -> str:
        if is_staff_login(request.user):
            return reverse("wagtailadmin_home")
        return super().get_login_redirect_url(request)

    def get_from_email(self) -> str:
        return settings.DEFAULT_FROM_EMAIL
