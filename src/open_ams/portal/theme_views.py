# SPDX-License-Identifier: AGPL-3.0-or-later
"""The theme's stylesheet and font files (D-0187), at ``/theme/`` for the portal and the website alike, so the portal
keeps its theme with the website off. Addresses carry the theme's version (``?v=``): a request with the current one
may be kept for a year, any other is checked again each time."""

from django.http import FileResponse, Http404, HttpRequest, HttpResponse
from django.urls import reverse
from django.utils.cache import patch_cache_control
from django.views.decorators.http import require_GET

from open_ams.portal import theme
from open_ams.portal.models import ThemeSettings


def _cache(request: HttpRequest, response: HttpResponse, settings: ThemeSettings) -> HttpResponse:
    if request.GET.get("v") == settings.version:
        patch_cache_control(response, public=True, max_age=31536000, immutable=True)
    else:
        patch_cache_control(response, no_cache=True)
    return response


@require_GET
def stylesheet(request: HttpRequest) -> HttpResponse:
    settings = ThemeSettings.load(request_or_site=request)

    def font_url(slot: str) -> str:
        return f"{reverse('theme:font', args=[slot])}?v={settings.version}"

    css = theme.stylesheet(settings, font_url)
    return _cache(request, HttpResponse(css, content_type="text/css; charset=utf-8"), settings)


@require_GET
def font(request: HttpRequest, slot: str) -> HttpResponse:
    settings = ThemeSettings.load(request_or_site=request)
    file = getattr(settings, f"{slot}_font_file", None) if slot in theme.FONT_SLOTS else None
    if not file:
        raise Http404
    _format, content_type = theme.font_format(file)
    response = FileResponse(file.open("rb"), content_type=content_type)
    response["X-Content-Type-Options"] = "nosniff"
    return _cache(request, response, settings)
