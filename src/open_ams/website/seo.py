# SPDX-License-Identifier: AGPL-3.0-or-later
"""Search engines and sharing (D-0185, #129): absolute addresses, the sitemap, ``robots.txt`` and the tags a page
puts in its head (canonical address, Open Graph and Twitter card).

Absolute addresses come from ``OPEN_AMS_BASE_URL`` when it is set, else from the request: Wagtail's own would use
the Site record's host name, which is ``localhost`` on an install nobody has edited.
"""

from django.conf import settings
from django.http import HttpRequest, HttpResponse
from wagtail.contrib.sitemaps.sitemap_generator import Sitemap as WagtailSitemap
from wagtail.images.models import SourceImageIOError

from open_ams.website.visibility import site_pages

SHARE_RENDITION = "max-1200x1200"


def absolute(request: HttpRequest | None, url: str | None) -> str:
    """The full address of ``url``; empty for no address (a page being previewed before its first save)."""
    if not url:
        return ""
    if url.startswith(("https://", "http://")):
        return url
    base = (settings.WAGTAILADMIN_BASE_URL or "").rstrip("/")
    if base:
        return base + url
    return request.build_absolute_uri(url) if request is not None else url


class Sitemap(WagtailSitemap):
    """Every live page of the site with no restriction on it, so members-only pages are left out."""

    def items(self):
        return site_pages(self.request).public().order_by("path").defer_streamfields().specific()

    def _urls(self, page, protocol, domain):
        return [
            {
                "item": item,
                "location": absolute(self.request, item.get_url(self.request)),
                "lastmod": self.lastmod(item),
            }
            for item in self.paginator.page(page).object_list
        ]


def sitemap(request: HttpRequest) -> HttpResponse:
    from django.contrib.sitemaps.views import sitemap as django_sitemap

    return django_sitemap(request, {"pages": Sitemap(request)})


def robots_txt(request: HttpRequest) -> HttpResponse:
    from open_ams.website.models import SearchEngineSettings

    text = SearchEngineSettings.load(request_or_site=request).robots_txt.strip()
    text = f"{text}\n\nSitemap: {absolute(request, '/sitemap.xml')}\n"
    return HttpResponse(text, content_type="text/plain; charset=utf-8")


def share_image_url(request: HttpRequest, image) -> str:
    """An absolute address of the image, at most 1200 pixels a side; empty if its file is missing."""
    try:
        rendition = image.get_rendition(SHARE_RENDITION)
    except SourceImageIOError:
        return ""
    return absolute(request, rendition.url)


def page_meta(request: HttpRequest, page) -> dict:
    """What the head of a page says about it to search engines and to sites it is shared on."""
    from open_ams.portal.models import ThemeSettings
    from open_ams.website.models import NewsPost

    url = absolute(request, page.get_url(request))
    own = page.sharing() if hasattr(page, "sharing") else None
    image, alt = own or (ThemeSettings.load(request_or_site=request).logo, "")
    return {
        "canonical": url,
        "title": page.seo_title or page.title,
        "description": page.search_description,
        "type": "article" if isinstance(page, NewsPost) else "website",
        "image": share_image_url(request, image) if image else "",
        "image_alt": alt,
        "large_image": own is not None,
    }
