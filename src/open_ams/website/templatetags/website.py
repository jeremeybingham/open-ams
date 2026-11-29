# SPDX-License-Identifier: AGPL-3.0-or-later
"""Template tags for website pages: the menus, the footer's contact details (D-0186) and the head's page tags (#129)."""

from django import template

from open_ams.website import seo
from open_ams.website.models import FooterSettings, Menu

register = template.Library()


@register.simple_tag(takes_context=True)
def site_menu(context, location: str) -> list:
    """The links of a menu. An empty main menu falls back to the home page's pages marked "show in menus"."""
    menu = Menu.objects.filter(location=location).first()
    links = [block.value for block in menu.items] if menu is not None else []
    if links or location != Menu.Location.MAIN:
        return [{"href": link.href, "text": link.text} for link in links if link.href]
    site = getattr(context.get("request"), "site", None) or _site(context)
    if site is None:
        return []
    pages = site.root_page.get_children().live().public().in_menu()
    return [{"href": page.url, "text": page.title} for page in pages]


def _site(context):
    from wagtail.models import Site

    request = context.get("request")
    return Site.find_for_request(request) if request is not None else None


@register.simple_tag
def footer_contact() -> FooterSettings:
    return FooterSettings.load()


@register.simple_tag(takes_context=True)
def page_meta(context, page) -> dict:
    """The canonical address, Open Graph and Twitter card values of a page (``open_ams.website.seo``)."""
    return seo.page_meta(context["request"], page)
