# SPDX-License-Identifier: AGPL-3.0-or-later
"""The people module in the Wagtail admin (D-0017): its URLs and its menu items (people, organizations)."""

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


class OrganizationsMenuItem(MenuItem):
    def is_shown(self, request) -> bool:
        return can(staff(request.user), "people.view_organization")


@hooks.register("register_admin_menu_item")
def register_organizations_menu_item() -> MenuItem:
    url = reverse_lazy("open_ams_people:organizations")
    return OrganizationsMenuItem(_("Organizations"), url, name="organizations", icon_name="site", order=201)


class DuplicatesMenuItem(MenuItem):
    def is_shown(self, request) -> bool:
        subject = staff(request.user)
        return can(subject, "people.view_duplicatepair") and can(subject, "people.view_person")


@hooks.register("register_admin_menu_item")
def register_duplicates_menu_item() -> MenuItem:
    url = reverse_lazy("open_ams_people:duplicates")
    return DuplicatesMenuItem(_("Possible duplicates"), url, name="duplicates", icon_name="resubmit", order=202)
