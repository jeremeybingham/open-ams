# SPDX-License-Identifier: AGPL-3.0-or-later
"""Page serving behind the ``OPEN_AMS_WEBSITE`` switch (D-0185).

The switch is read on each request rather than when the URLs load, so tests and a settings change see it at once.
"""

from django.conf import settings
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import redirect
from wagtail import views as wagtail_views


def serve(request: HttpRequest, path: str) -> HttpResponse:
    if not settings.WEBSITE:
        if path == "":
            return redirect("portal:home")  # temporary: turning the website on gives / to the home page
        raise Http404
    return wagtail_views.serve(request, path)


def authenticate_with_password(request: HttpRequest, page_view_restriction_id: int, page_id: int) -> HttpResponse:
    if not settings.WEBSITE:
        raise Http404
    return wagtail_views.authenticate_with_password(request, page_view_restriction_id, page_id)
