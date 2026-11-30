# SPDX-License-Identifier: AGPL-3.0-or-later
"""Wagtail's front-end URLs with the switch in front (``wagtail.urls`` otherwise).

While ``OPEN_AMS_WEBSITE`` is off the patterns match only ``/`` (which redirects to the portal), so every other
address resolves, redirects and logs as if they were not there. The switch is read on each request, not when the URLs
load. Wagtail's own front-end login (``_util/login/``) only redirects: logins go through the one login page (D-0078),
set as ``WAGTAIL_FRONTEND_LOGIN_URL``; Wagtail still looks the name up. With the website on these patterns match
every path, so they come last in ``open_ams.urls``.
"""

from django.conf import settings
from django.urls import URLPattern, path, re_path
from django.views.generic import RedirectView
from wagtail.documents.views import serve as documents

from open_ams.website import seo, views


class WhenWebsiteOn(URLPattern):
    """A URL pattern that matches only while the website is on, except for ``/``."""

    def resolve(self, path):
        if not settings.WEBSITE and path != "":
            return None
        return super().resolve(path)


def _switched(pattern: URLPattern) -> URLPattern:
    return WhenWebsiteOn(pattern.pattern, pattern.callback, pattern.default_args, pattern.name)


urlpatterns = [
    _switched(
        path(
            "_util/authenticate_with_password/<int:page_view_restriction_id>/<int:page_id>/",
            views.authenticate_with_password,
            name="wagtailcore_authenticate_with_password",
        )
    ),
    _switched(
        path(
            "_util/login/",
            RedirectView.as_view(pattern_name="account_login", query_string=True),
            name="wagtailcore_login",
        )
    ),
    # Documents linked from pages, through Wagtail's view (collection restrictions, whichever storage holds them;
    # #132). Before the page pattern, like search.
    _switched(re_path(r"^documents/(\d+)/(.*)$", documents.serve, name="wagtaildocs_serve")),
    _switched(
        path(
            "documents/authenticate_with_password/<int:restriction_id>/",
            documents.authenticate_with_password,
            name="wagtaildocs_authenticate_with_password",
        )
    ),
    # Search engines and page search (#129); before the page pattern, which would take /search/ as a page's path.
    _switched(path("sitemap.xml", seo.sitemap, name="website_sitemap")),
    _switched(path("robots.txt", seo.robots_txt, name="website_robots_txt")),
    _switched(path("search/", views.search, name="website_search")),
    # Wagtail's own pattern (WAGTAIL_APPEND_SLASH on): path segments each ending in a slash, or nothing for /.
    _switched(re_path(r"^((?:[\w\-]+/)*)$", views.serve, name="wagtail_serve")),
]
