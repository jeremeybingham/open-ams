# SPDX-License-Identifier: AGPL-3.0-or-later
"""The messages logins send (D-0062, D-0078): codes and reset links are secret kinds (cleared once handed off), and a
security notice tells a person about changes to their login."""

from django.utils.translation import gettext_lazy as _

from open_ams.notifications import MessageKind, register_kind

# The events of the security notice: allauth's notification mails, by the last part of their template name.
NOTICE_EVENTS = {
    "password_changed": _("Your password was changed."),
    "password_set": _("A password was set for your login."),
    "password_reset": _("Your password was reset."),
    "email_changed": _("The email address of your login was changed."),
    "email_deleted": _("An email address was removed from your login."),
    "email_confirm": _("An email address of your login was confirmed."),
    "totp_activated": _("An authenticator app was set up for your login."),
    "totp_deactivated": _("The authenticator app was removed from your login."),
    "webauthn_added": _("A security key or passkey was added to your login."),
    "webauthn_removed": _("A security key or passkey was removed from your login."),
    "recovery_codes_generated": _("New recovery codes were made for your login."),
}

register_kind(
    MessageKind("accounts.login_code", _("Login code"), topic="account", merge_fields=("code",), secret=True),
    MessageKind(
        "accounts.password_reset", _("Password reset"), topic="account", merge_fields=("reset_url",), secret=True
    ),
    MessageKind(
        "accounts.email_confirmation",
        _("Email address confirmation"),
        topic="account",
        merge_fields=("code",),
        secret=True,
    ),
    MessageKind(
        "accounts.invitation",
        _("Invitation to the member portal"),
        topic="account",
        merge_fields=("invite_url", "days", "membership_type"),
        secret=True,
    ),
    MessageKind(
        "accounts.signup_code",
        _("Code to confirm an email address"),
        topic="account",
        merge_fields=("code",),
        secret=True,
    ),
    MessageKind("accounts.security_notice", _("Login security notice"), topic="account", merge_fields=("event",)),
)
