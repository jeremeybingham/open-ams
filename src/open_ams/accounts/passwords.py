# SPDX-License-Identifier: AGPL-3.0-or-later
"""The breached-password check (D-0100): a new password must not be on a list of passwords seen in breaches.

Online, it asks the Pwned Passwords range API with the first five characters of the password's SHA-1 hash only
(k-anonymity: the password and its full hash never leave the server). When that service cannot be reached, or the
install is set to work offline (OPEN_AMS_PASSWORD_BREACH_CHECK=local), it uses Django's list of 20,000 common
passwords instead. Nothing about the password is logged."""

import hashlib
import logging
import urllib.request
from typing import Any

from django.conf import settings
from django.contrib.auth.password_validation import CommonPasswordValidator
from django.core.exceptions import ValidationError
from django.utils.translation import gettext as _

logger = logging.getLogger(__name__)

RANGE_API = "https://api.pwnedpasswords.com/range/"


def times_breached(password: str, *, timeout: float = 3.0) -> int:
    """How often the password appears in the breach list; raises OSError when the service cannot be reached."""
    digest = hashlib.sha1(password.encode(), usedforsecurity=False).hexdigest().upper()
    prefix, suffix = digest[:5], digest[5:]
    request = urllib.request.Request(
        RANGE_API + prefix, headers={"Add-Padding": "true", "User-Agent": "open-ams password check"}
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        body = response.read().decode()
    for line in body.splitlines():
        candidate, _sep, count = line.strip().partition(":")
        if candidate == suffix:
            return int(count or 0)  # padding lines have a count of 0
    return 0


class BreachedPasswordValidator:
    def validate(self, password: str, user: Any = None) -> None:
        if settings.PASSWORD_BREACH_CHECK == "online":
            try:
                breached = times_breached(password) > 0
            except OSError, ValueError:
                logger.warning("password breach service unreachable; checked the local list instead")
            else:
                if breached:
                    raise ValidationError(self._message(), code="password_breached")
                return
        try:
            CommonPasswordValidator().validate(password)
        except ValidationError:
            raise ValidationError(self._message(), code="password_breached") from None

    def get_help_text(self) -> str:
        return _("Your password can't be one that has appeared in a data breach or is commonly used.")

    @staticmethod
    def _message() -> str:
        return _("This password has appeared in a data breach or is commonly used. Choose another.")
