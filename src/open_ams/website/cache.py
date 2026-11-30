# SPDX-License-Identifier: AGPL-3.0-or-later
"""The page cache and cache headers of public pages (D-0185, #132).

A page goes in the cache (``settings.CACHES["pages"]``, a table of its own) only when it is the same for everyone who
could get it: a plain GET or HEAD with no query string, from a visitor who sends no session cookie, answered 200 by a
page with no view restriction (members-only pages among them), and rendering it set no cookie (a form's CSRF token, a
session, a message). Only such visitors are answered from it. Those pages say ``Cache-Control: public`` with
``WEBSITE_MAX_AGE`` and ``Vary: Cookie``; every other page answer says ``private``, so no shared cache (a CDN, a
proxy) keeps what a signed-in member saw.

The whole cache is emptied whenever something any page may show changes: a page (published, unpublished, moved,
deleted, its restrictions), a menu, a site setting (footer, theme, search engines), an image, a document, a redirect,
and what blocks show (groups, their members and positions, people, published reports and their runs). What changes
only with the date (a term ending today) shows once the entry expires, after ``WEBSITE_PAGE_CACHE_SECONDS``.
"""

import hashlib

from django.conf import settings
from django.core.cache import caches
from django.db import transaction
from django.db.models.signals import post_delete, post_save
from django.http import HttpRequest, HttpResponse
from django.utils.cache import patch_cache_control, patch_vary_headers
from wagtail.contrib.redirects.models import Redirect
from wagtail.contrib.settings.models import BaseGenericSetting
from wagtail.documents.models import AbstractDocument
from wagtail.images.models import AbstractImage
from wagtail.models import Page, PageViewRestriction, Site
from wagtail.signals import page_published, page_unpublished, post_page_move

CACHE = "pages"


def _cache():
    return caches[CACHE]


def key(request: HttpRequest) -> str | None:
    """The cache key for this request, or None when its answer may differ from one visitor to the next."""
    if request.method not in ("GET", "HEAD") or request.META.get("QUERY_STRING"):
        return None
    if settings.SESSION_COOKIE_NAME in request.COOKIES:
        return None  # signed in, or was: never served from the cache, never put in it
    place = f"{request.get_host()}{request.path}".encode()
    return "page:" + hashlib.sha256(place).hexdigest()


def cached(request: HttpRequest) -> HttpResponse | None:
    """The stored answer for this request, if there is one."""
    found = key(request) if settings.WEBSITE_PAGE_CACHE_SECONDS else None
    return _cache().get(found) if found else None


def _shareable(request: HttpRequest, response: HttpResponse) -> bool:
    if key(request) is None or getattr(request, "website_private", False):
        return False
    if response.status_code != 200 or response.streaming or response.cookies:
        return False
    if request.META.get("CSRF_COOKIE_NEEDS_UPDATE"):
        return False  # the page holds a CSRF token (a form): it belongs to this visitor
    session = getattr(request, "session", None)
    if session is not None and session.modified:
        return False
    messages = getattr(request, "_messages", None)
    return not (messages is not None and (messages.used or messages.added_new))


def finish(request: HttpRequest, response: HttpResponse) -> HttpResponse:
    """Set the cache headers on a page's answer and keep it when everyone would get the same."""
    if hasattr(response, "render") and not response.is_rendered:
        response.render()  # what the page used (a CSRF token, the session) is known only once it is rendered
    if not _shareable(request, response):
        patch_cache_control(response, private=True)
        return response
    patch_cache_control(response, public=True, max_age=settings.WEBSITE_MAX_AGE)
    patch_vary_headers(response, ["Cookie"])
    if settings.WEBSITE_PAGE_CACHE_SECONDS:
        _cache().set(key(request), response, settings.WEBSITE_PAGE_CACHE_SECONDS)
    return response


def purge() -> None:
    """Empty the page cache now and again once the current transaction commits.

    The table is in the same database, so emptying it now is part of the change (undone if it rolls back); emptying
    it again on commit drops what another request stored meanwhile from the old content.
    """
    _cache().clear()
    transaction.on_commit(_cache().clear)


# What pages show. Renditions are left out: they are made while pages render, and change nothing a page shows.
WATCHED = (Page, PageViewRestriction, Site, BaseGenericSetting, AbstractImage, AbstractDocument, Redirect)


# Models of other modules that page blocks show (the people list, D-0186; the published report block, D-0081), and of
# this app, by label: this module is imported by its models and must not import upward. A group turned private or a
# name changed must leave the public pages at once, not when the entry expires.
WATCHED_LABELS = frozenset(
    {
        "website.Menu",
        "website.MembersOnly",
        "groups.Group",
        "groups.GroupMembership",
        "groups.Position",
        "people.Person",
        "reports.Publication",
        "reports.PublishedRun",
    }
)


def _changed(sender, instance=None, **kwargs) -> None:
    if isinstance(instance, WATCHED) or sender._meta.label in WATCHED_LABELS:
        purge()


def _page_event(sender, **kwargs) -> None:
    purge()


def connect() -> None:
    """Called from the app's ready(): purge on every change listed above."""
    post_save.connect(_changed, dispatch_uid="open_ams.website.cache.saved")
    post_delete.connect(_changed, dispatch_uid="open_ams.website.cache.deleted")
    for signal in (page_published, page_unpublished, post_page_move):
        signal.connect(_page_event, dispatch_uid=f"open_ams.website.cache.{id(signal)}")
