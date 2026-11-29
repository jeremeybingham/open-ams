# SPDX-License-Identifier: AGPL-3.0-or-later
"""Which pages a request may see (#129): the site's live pages less those behind a restriction it does not pass.

Search lists only these; the sitemap lists only pages with no restriction at all. Members-only pages (#130) are
restrictions too, so they drop out of both the same way.
"""

from wagtail.models import Page, PageViewRestriction, Site

from open_ams.website import members_only


def site_pages(request):
    """The live pages of the request's site (one site per install, D-0185), the home page included."""
    site = Site.find_for_request(request) or Site.objects.filter(is_default_site=True).first()
    if site is None:
        return Page.objects.none()
    return site.root_page.get_descendants(inclusive=True).live()


def passes(restriction: PageViewRestriction, request) -> bool:
    """Whether the request passes one view restriction: Wagtail's own check, then a members-only rule standing on
    it (#130)."""
    if not restriction.accept_request(request):
        return False
    rule = getattr(restriction, "members_only", None)
    return rule is None or members_only.admits(rule, request.user)


def visible_pages(request):
    pages = site_pages(request)
    restrictions = PageViewRestriction.objects.select_related("page", "members_only").prefetch_related(
        "members_only__membership_types", "members_only__groups"
    )
    for restriction in restrictions:
        if not passes(restriction, request):
            pages = pages.not_descendant_of(restriction.page, inclusive=True)
    return pages
