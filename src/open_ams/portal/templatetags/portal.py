# SPDX-License-Identifier: AGPL-3.0-or-later
"""``{% portal_nav %}``: the portal's navigation, also on the login pages allauth renders in the portal's look.
``{% theme_head %}`` and ``{% site_brand %}``: the theme's favicon and stylesheet, and the logo with the site name, for
the portal and the website (D-0187)."""

from typing import Any

from django import template
from django.conf import settings
from django.urls import reverse
from django.utils.translation import gettext as _

from open_ams.accounts.middleware import is_staff_login
from open_ams.portal.models import ThemeSettings
from open_ams.portal.registry import pages

register = template.Library()


@register.inclusion_tag("portal/nav.html", takes_context=True)
def portal_nav(context: dict[str, Any]) -> dict[str, Any]:
    request = context.get("request")
    user = getattr(request, "user", None)
    if request is None or user is None or not user.is_authenticated:
        return {"items": [], "signed_in": False}
    items = []
    for page in pages(request):
        url = reverse(page.url_name)
        current = request.path == url or (url != reverse("portal:home") and request.path.startswith(url))
        items.append({"label": page.label, "url": url, "current": current})
    if is_staff_login(user):  # staff with a member record of their own reach the staff shell from here (#120)
        items.append({"label": _("Staff admin"), "url": reverse("wagtailadmin_home"), "current": False})
    return {"items": items, "signed_in": True, "csrf_token": context.get("csrf_token")}


@register.simple_tag
def portal_site_name() -> str:
    return settings.SITE_NAME


def _theme(context: dict[str, Any]) -> ThemeSettings:
    request = context.get("request")
    return ThemeSettings.load(request_or_site=request) if request is not None else ThemeSettings.load()


@register.inclusion_tag("portal/includes/theme_head.html", takes_context=True)
def theme_head(context: dict[str, Any]) -> dict[str, Any]:
    """The favicon and the theme's stylesheet; put it after the page's own stylesheet so the theme wins."""
    return {"theme": _theme(context)}


@register.inclusion_tag("portal/includes/brand.html", takes_context=True)
def site_brand(context: dict[str, Any], href: str = "") -> dict[str, Any]:
    """The logo and the site name, linked to ``href`` when given."""
    return {"theme": _theme(context), "site_name": settings.SITE_NAME, "href": href}
