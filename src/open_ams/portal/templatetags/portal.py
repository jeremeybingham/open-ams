# SPDX-License-Identifier: AGPL-3.0-or-later
"""``{% portal_nav %}``: the portal's navigation, also on the login pages allauth renders in the portal's look."""

from typing import Any

from django import template
from django.conf import settings
from django.urls import reverse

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
    return {"items": items, "signed_in": True, "csrf_token": context.get("csrf_token")}


@register.simple_tag
def portal_site_name() -> str:
    return settings.SITE_NAME
