# SPDX-License-Identifier: AGPL-3.0-or-later
"""API client tokens (D-0107, D-0172): making, checking and revoking them, the client's subject and its rate limit.

A token reads ``oams_<prefix>_<secret>``. Only the prefix (to find the client) and a SHA-256 hash of the whole token
are stored; the token is shown once, when it is made. The secret has 256 bits, so a plain hash is enough (no slow
password hash on every call).
"""

import datetime
import hashlib
import hmac
import secrets
from typing import Any

from django.db import transaction
from django.utils import timezone

from open_ams.api import resources
from open_ams.api.models import ApiCall, ApiClient
from open_ams.permissions import Subject, api_client

TOKEN_START = "oams_"
RATE_WINDOW = datetime.timedelta(minutes=1)


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _new_token() -> tuple[str, str]:
    prefix = secrets.token_hex(4)
    while ApiClient.objects.filter(prefix=prefix).exists():
        prefix = secrets.token_hex(4)
    return prefix, f"{TOKEN_START}{prefix}_{secrets.token_urlsafe(32)}"


@transaction.atomic
def create_client(user: Any, *, name: str, **fields: Any) -> tuple[ApiClient, str]:
    """Make a client; returns it and its token, which is never available again."""
    prefix, token = _new_token()
    client = ApiClient.objects.create(name=name, prefix=prefix, token_hash=_hash(token), created_by=user, **fields)
    return client, token


def revoke(client: ApiClient) -> None:
    if client.revoked_at is None:
        client.revoked_at = timezone.now()
        client.save(update_fields=["revoked_at", "updated_at"])


def authenticate(token: str) -> ApiClient | None:
    """The active client the token belongs to, or None."""
    if not token.startswith(TOKEN_START):
        return None
    prefix, _, secret = token.removeprefix(TOKEN_START).partition("_")
    if not secret:
        return None
    client = ApiClient.objects.filter(prefix=prefix).first()
    if client is None or not hmac.compare_digest(client.token_hash, _hash(token)) or not client.active:
        return None
    return client


def subject(client: ApiClient) -> Subject:
    """The client as the permission service sees it: the permissions of its access, and its record scopes."""
    return api_client(
        client,
        permissions=resources.permissions_for(client.access),
        scopes=client.record_scopes or None,
    )


def over_limit(client: ApiClient) -> bool:
    """Whether the client has used up its calls for the last minute (calls refused for the limit do not count)."""
    since = timezone.now() - RATE_WINDOW
    used = ApiCall.objects.filter(client=client, at__gte=since).exclude(status=429).count()
    return used >= client.rate_limit


def last_call(client: ApiClient) -> datetime.datetime | None:
    return client.calls.order_by("-at").values_list("at", flat=True).first()
