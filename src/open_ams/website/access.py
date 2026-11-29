# SPDX-License-Identifier: AGPL-3.0-or-later
"""The website's part of the permission service (D-0106): who edits the menus and the footer. Page rights and the
"Website editor" starter role come with members-only pages (#130)."""

from open_ams.permissions import grant

grant("executive", "website.add_menu", "website.change_menu", "website.delete_menu", "website.change_footersettings")
grant("read_only", "website.view_menu")
