# SPDX-License-Identifier: AGPL-3.0-or-later
"""The lists module in the Wagtail admin (D-0138, D-0170): the "Saved lists" menu item and screens, and tags under
Settings. Every check goes through the permission service."""

from django.urls import include, path, reverse_lazy
from django.utils.translation import gettext_lazy as _
from wagtail import hooks
from wagtail.admin.menu import MenuItem
from wagtail.admin.ui.tables import Column
from wagtail.admin.viewsets.model import ModelViewSet

from open_ams.core.tables import YesNoColumn
from open_ams.lists.models import Tag
from open_ams.permissions import can, staff
from open_ams.permissions.wagtail import ServicePermissionPolicy


class TagViewSet(ModelViewSet):
    model = Tag
    icon = "tag"
    menu_label = _("Tags")
    add_to_settings_menu = True
    menu_order = 320
    search_fields = ("code", "label")
    list_display = ("label", Column("code", label=_("code")), YesNoColumn("active"))
    list_filter = ("active",)
    form_fields = ("label", "code", "order", "active")

    @property
    def permission_policy(self):
        return ServicePermissionPolicy(self.model)


@hooks.register("register_admin_viewset")
def register_viewset() -> ModelViewSet:
    return TagViewSet("list_tags")


@hooks.register("register_admin_urls")
def register_urls() -> list:
    return [path("lists/", include("open_ams.lists.urls_staff"))]


class ListsMenuItem(MenuItem):
    def is_shown(self, request) -> bool:
        return can(staff(request.user), "lists.view_savedlist")


@hooks.register("register_admin_menu_item")
def register_menu_item() -> MenuItem:
    return ListsMenuItem(_("Saved lists"), reverse_lazy("open_ams_lists:index"), icon_name="list-ul", order=240)
