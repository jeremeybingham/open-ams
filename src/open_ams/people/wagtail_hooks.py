# SPDX-License-Identifier: AGPL-3.0-or-later
"""The people module in the Wagtail admin (D-0017): its URLs and its menu item."""

from django.urls import include, path, reverse_lazy
from django.utils.translation import gettext_lazy as _
from wagtail import hooks
from wagtail.admin.menu import MenuItem

from open_ams.permissions import can, staff


@hooks.register("register_admin_urls")
def register_urls() -> list:
    return [path("people/", include("open_ams.people.urls_staff"))]


class PeopleMenuItem(MenuItem):
    def is_shown(self, request) -> bool:
        return can(staff(request.user), "people.view_person")


@hooks.register("register_admin_menu_item")
def register_menu_item() -> MenuItem:
    return PeopleMenuItem(_("People"), reverse_lazy("open_ams_people:list"), icon_name="group", order=200)
