# SPDX-License-Identifier: AGPL-3.0-or-later
"""The imports in the Wagtail admin (D-0138, #184): the "Imports" menu item and its screens."""

from django.urls import include, path, reverse_lazy
from django.utils.translation import gettext_lazy as _
from wagtail import hooks
from wagtail.admin.menu import MenuItem

from open_ams.permissions import can, staff


@hooks.register("register_admin_urls")
def register_urls() -> list:
    return [path("imports/", include("open_ams.imports.urls_staff"))]


class ImportsMenuItem(MenuItem):
    def is_shown(self, request) -> bool:
        return can(staff(request.user), "imports.view_importrun")


@hooks.register("register_admin_menu_item")
def register_menu_item() -> MenuItem:
    return ImportsMenuItem(_("Imports"), reverse_lazy("open_ams_imports:index"), icon_name="upload", order=255)
