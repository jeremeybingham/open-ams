# SPDX-License-Identifier: AGPL-3.0-or-later
"""The website's part of the permission service (D-0106): who edits the menus, the footer, what robots.txt says and
the redirects (#129). Page rights and the "Website editor" starter role come with members-only pages (#130)."""

from open_ams.permissions import grant

grant("executive", "website.add_menu", "website.change_menu", "website.delete_menu", "website.change_footersettings")
grant("executive", "website.change_searchenginesettings")
grant(
    "executive", "wagtailredirects.add_redirect", "wagtailredirects.change_redirect", "wagtailredirects.delete_redirect"
)
grant("read_only", "website.view_menu")
