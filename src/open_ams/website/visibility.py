# SPDX-License-Identifier: AGPL-3.0-or-later
"""Which pages a request may see (#129): the site's live pages less those behind a restriction it does not pass.

Search lists only these; the sitemap lists only pages with no restriction at all. Members-only pages (#130) are
restrictions too, so they drop out of both the same way.
"""

from wagtail.models import Page, PageViewRestriction, Site


def site_pages(request):
    """The live pages of the request's site (one site per install, D-0185), the home page included."""
    site = Site.find_for_request(request) or Site.objects.filter(is_default_site=True).first()
    if site is None:
        return Page.objects.none()
    return site.root_page.get_descendants(inclusive=True).live()


def visible_pages(request):
    pages = site_pages(request)
    for restriction in PageViewRestriction.objects.select_related("page"):
        if not restriction.accept_request(request):
            pages = pages.not_descendant_of(restriction.page, inclusive=True)
    return pages
