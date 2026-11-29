# SPDX-License-Identifier: AGPL-3.0-or-later
"""Spam checks for website forms (#131, D-0185), with no outside service:

- a **honeypot**: a text field hidden from people (and from screen readers) that robots fill in;
- a **minimum fill time**: the form carries a signed time of when it was shown; one sent back sooner than
  ``WEBSITE_FORM_MIN_SECONDS`` (or with the time missing or forged) is taken for a robot;
- a **rate limit** per client address: ``WEBSITE_FORM_RATE_LIMIT`` posts an hour, counted in the cache under a hash
  of the address, so no address is stored.

A caught post is counted by reason in ``open_ams_website_form_spam_total`` and not stored. The honeypot and the fill
time answer as if the form was sent, so a robot learns nothing; the rate limit answers 429.
"""

import hashlib
import time

from django.conf import settings
from django.core import signing
from django.core.cache import cache
from django.core.exceptions import ImproperlyConfigured, PermissionDenied
from django.http import HttpRequest
from prometheus_client import Counter

HONEYPOT = "website-url"  # robots fill it in; a hyphen, so no field an editor adds can share the name
SHOWN_AT = "form-shown-at"
_SALT = "open_ams.website.form"
WINDOW_SECONDS = 3600
MAX_AGE_SECONDS = 86400  # a form left open longer than a day is sent again

CAUGHT = Counter("open_ams_website_form_spam", "Website form posts taken for spam and not stored", ["reason"])


def shown_at_token() -> str:
    """The signed time the form is shown, for its hidden field."""
    return signing.dumps(time.time(), salt=_SALT)


def caught(request: HttpRequest) -> str | None:
    """Why a form post looks like spam (``honeypot``, ``too_fast``, ``no_time``), or None. Counts what it catches."""
    reason = _reason(request)
    if reason:
        CAUGHT.labels(reason).inc()
    return reason


def _reason(request: HttpRequest) -> str | None:
    if request.POST.get(HONEYPOT, ""):
        return "honeypot"
    try:
        shown = float(signing.loads(request.POST.get(SHOWN_AT, ""), salt=_SALT, max_age=MAX_AGE_SECONDS))
    except signing.BadSignature, TypeError, ValueError:  # SignatureExpired is a BadSignature
        return "no_time"
    if time.time() - shown < settings.WEBSITE_FORM_MIN_SECONDS:
        return "too_fast"
    return None


def over_limit(request: HttpRequest) -> bool:
    """Count this post against the client's address; True (and counted as ``rate_limit``) once over the limit."""
    key = f"website-form:{_address_hash(request)}:{int(time.time() // WINDOW_SECONDS)}"
    cache.add(key, 0, WINDOW_SECONDS)
    try:
        used = cache.incr(key)
    except ValueError:  # expired between add and incr
        cache.set(key, 1, WINDOW_SECONDS)
        used = 1
    if used > settings.WEBSITE_FORM_RATE_LIMIT:
        CAUGHT.labels("rate_limit").inc()
        return True
    return False


def _address_hash(request: HttpRequest) -> str:
    from allauth.account.adapter import get_adapter

    # The client's address as the login rate limits see it (OPEN_AMS_TRUSTED_PROXY_COUNT), hashed with the secret key.
    try:
        address = get_adapter(request).get_client_ip(request) or ""
    except PermissionDenied, ImproperlyConfigured:
        address = ""
    return hashlib.sha256(f"{settings.SECRET_KEY}:{address}".encode()).hexdigest()[:32]
