# SPDX-License-Identifier: AGPL-3.0-or-later
from django.templatetags.static import static
from django.utils.html import format_html_join
from django.utils.safestring import SafeString
from wagtail import hooks


@hooks.register("insert_global_admin_css")
def branding_css() -> SafeString:
    """The staff colours, then the mark's layout, on every staff page."""
    files = ("branding/staff-colours.css", "branding/staff.css")
    return format_html_join("", '<link rel="stylesheet" href="{}">', ((static(name),) for name in files))
