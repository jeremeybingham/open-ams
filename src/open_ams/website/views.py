# SPDX-License-Identifier: AGPL-3.0-or-later
"""Page serving and page search behind the ``OPEN_AMS_WEBSITE`` switch (D-0185, #129). A page behind a view
restriction, members-only pages among them (#130), is answered with ``Cache-Control: private``; public pages for
visitors without a session come from the page cache (``open_ams.website.cache``, #132).

The switch is read on each request rather than when the URLs load, so tests and a settings change see it at once.
"""

from django.conf import settings
from django.core.paginator import Paginator
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import redirect
from django.template.response import TemplateResponse
from wagtail import views as wagtail_views

from open_ams.website import cache
from open_ams.website.visibility import visible_pages

RESULTS_PER_PAGE = 10
MAX_QUERY = 200


def serve(request: HttpRequest, path: str) -> HttpResponse:
    if not settings.WEBSITE:
        if path == "":
            return redirect("portal:home")  # temporary: turning the website on gives / to the home page
        raise Http404
    hit = cache.cached(request)
    if hit is not None:
        return hit
    # A page behind any restriction, or shown to someone signed in, is answered private and never cached (#132).
    return cache.finish(request, wagtail_views.serve(request, path))


def authenticate_with_password(request: HttpRequest, page_view_restriction_id: int, page_id: int) -> HttpResponse:
    if not settings.WEBSITE:
        raise Http404
    return wagtail_views.authenticate_with_password(request, page_view_restriction_id, page_id)


def search(request: HttpRequest) -> HttpResponse:
    """Page search on PostgreSQL full text (D-0020): the pages this visitor may see, best match first."""
    query = request.GET.get("q", "").strip()[:MAX_QUERY]
    results = None
    if query:
        found = visible_pages(request).specific().search(query)
        results = Paginator(found, RESULTS_PER_PAGE).get_page(request.GET.get("page"))
    response = TemplateResponse(request, "website/search.html", {"query": query, "results": results})
    response["X-Robots-Tag"] = "noindex"
    return response
