# SPDX-License-Identifier: AGPL-3.0-or-later
"""The website's part of the permission service (D-0106): who edits the menus, the footer, what robots.txt says,
the redirects (#129) and the members-only pages (#130), and the "Website editor" starter role.

The website editor edits and publishes pages, images and documents (Wagtail's page and collection rights, given in
``roles.py``) and the website's settings, and holds no permission on people, memberships or any other member data.
Form submissions (#131) are personal data: reading them needs ``website.view_form_submissions`` (the executive role)
as well as the page rights; the website editor builds forms but does not read what was sent.
Choosing the membership types and groups of a members-only page lists their names, which are configuration.
"""

from django.utils.translation import gettext_lazy as _

from open_ams.permissions import StarterRole, grant, register_starter_role

register_starter_role(
    StarterRole(
        "website_editor",
        _("Website editor"),
        _("Edits and publishes the website's pages, images, menus and settings; sees no member data."),
    )
)

_SETTINGS = (
    "website.add_menu",
    "website.change_menu",
    "website.delete_menu",
    "website.view_menu",
    "website.change_footersettings",
    "website.change_searchenginesettings",
    "wagtailredirects.add_redirect",
    "wagtailredirects.change_redirect",
    "wagtailredirects.delete_redirect",
    "website.add_membersonly",
    "website.change_membersonly",
    "website.delete_membersonly",
    "website.view_membersonly",
)
grant("executive", *_SETTINGS, "website.view_form_submissions")
grant("website_editor", "wagtailadmin.access_admin", *_SETTINGS)
grant("read_only", "website.view_menu", "website.view_membersonly")
