# SPDX-License-Identifier: AGPL-3.0-or-later
"""Helpers shared by test modules."""

from allauth.mfa.models import Authenticator


def with_mfa(user):
    """Give a staff login a second factor, so the staff MFA rule (D-0141) lets it through to the admin."""
    Authenticator.objects.create(user=user, type=Authenticator.Type.TOTP, data={"secret": "test"})
    return user
