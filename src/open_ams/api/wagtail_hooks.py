# SPDX-License-Identifier: AGPL-3.0-or-later
"""The API module in the Wagtail admin (D-0138, D-0172): "API clients" under Settings."""

from django.urls import include, path, reverse_lazy
from django.utils.translation import gettext_lazy as _
from wagtail import hooks
from wagtail.admin.menu import MenuItem

from open_ams.permissions import can, staff


@hooks.register("register_admin_urls")
def register_urls() -> list:
    return [path("api-clients/", include("open_ams.api.urls_staff"))]


class ApiClientsMenuItem(MenuItem):
    def is_shown(self, request) -> bool:
        return can(staff(request.user), "api.view_apiclient")


@hooks.register("register_settings_menu_item")
def register_menu_item() -> MenuItem:
    return ApiClientsMenuItem(_("API clients"), reverse_lazy("open_ams_api:index"), icon_name="link", order=900)
