# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the current request is, for log lines and error reports: its ID, its route and its user's ID.

The route is the URL pattern (``portal/contacts/<uuid:pk>/``), never the path: paths can hold record identifiers and
one-time keys (password reset links), so they stay out of logs and metrics (D-0099).
"""

from contextvars import ContextVar
from dataclasses import dataclass, field

from django.utils.functional import empty


@dataclass
class RequestInfo:
    request_id: str
    request: object = field(repr=False)
    route: str | None = None


current: ContextVar[RequestInfo | None] = ContextVar("open_ams_request", default=None)


def user_id(request, *, evaluate: bool = False) -> int | None:
    """The ID of the request's logged-in user, or None. Without ``evaluate`` a user not loaded yet is not loaded (a
    log line must never query the database)."""
    user = getattr(request, "__dict__", {}).get("user")
    if user is None:
        return None
    if not evaluate and getattr(user, "_wrapped", None) is empty:
        return None
    if not getattr(user, "is_authenticated", False):
        return None
    return user.pk
