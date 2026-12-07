# SPDX-License-Identifier: AGPL-3.0-or-later
"""Notes, tasks and the search box in the Wagtail admin (#187): their URLs, the Tasks menu item and the search area the
sidebar's search box submits to (Wagtail uses the first registered area, so ours has the lowest order)."""

from django.urls import include, path, reverse_lazy
from django.utils.translation import gettext_lazy as _
from wagtail import hooks
from wagtail.admin.menu import MenuItem
from wagtail.admin.search import SearchArea

from open_ams.permissions import can, staff
from open_ams.staffwork import search


@hooks.register("register_admin_urls")
def register_urls() -> list:
    return [path("work/", include("open_ams.staffwork.urls_staff"))]


class TasksMenuItem(MenuItem):
    def is_shown(self, request) -> bool:
        return can(staff(request.user), "staffwork.view_task")


@hooks.register("register_admin_menu_item")
def register_menu_item() -> MenuItem:
    return TasksMenuItem(
        _("Tasks"), reverse_lazy("open_ams_staffwork:tasks"), name="tasks", icon_name="clipboard-list", order=205
    )


class MemberSearchArea(SearchArea):
    def is_shown(self, request) -> bool:
        return search.usable(staff(request.user))


@hooks.register("register_admin_search_area")
def register_search_area() -> SearchArea:
    return MemberSearchArea(
        _("Members"), reverse_lazy("open_ams_staffwork:search"), name="members", icon_name="user", order=1
    )
