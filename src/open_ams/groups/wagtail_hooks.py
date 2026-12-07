# SPDX-License-Identifier: AGPL-3.0-or-later
"""The groups module in the Wagtail admin (#186): group types and positions under Settings, the staff screens for
groups (list, group page, adding people) and the Groups menu item. Every check goes through the permission service."""

from django.urls import include, path, reverse_lazy
from django.utils.translation import gettext_lazy as _
from wagtail import hooks
from wagtail.admin.menu import MenuItem
from wagtail.admin.ui.tables import Column
from wagtail.admin.viewsets.model import ModelViewSet

from open_ams.core.tables import YesNoColumn
from open_ams.groups.models import GroupType, Position
from open_ams.permissions import can, staff
from open_ams.permissions.wagtail import ServicePermissionPolicy


class _CodeListViewSet(ModelViewSet):
    icon = "tag"
    add_to_settings_menu = True
    search_fields = ("code", "label")
    list_display = ("label", Column("code", label=_("code")), YesNoColumn("active"))
    list_filter = ("active",)
    form_fields = ("label", "code", "order", "active")

    @property
    def permission_policy(self):
        return ServicePermissionPolicy(self.model)


class GroupTypeViewSet(_CodeListViewSet):
    model = GroupType
    menu_label = _("Group types")
    menu_order = 310


class PositionViewSet(_CodeListViewSet):
    model = Position
    menu_label = _("Group positions")
    menu_order = 311


@hooks.register("register_admin_viewset")
def register_viewsets() -> list[ModelViewSet]:
    return [GroupTypeViewSet("group_types"), PositionViewSet("group_positions")]


@hooks.register("register_admin_urls")
def register_urls() -> list:
    return [path("association-groups/", include("open_ams.groups.urls_staff"))]


class GroupsMenuItem(MenuItem):
    def is_shown(self, request) -> bool:
        return can(staff(request.user), "groups.view_group")


@hooks.register("register_admin_menu_item")
def register_menu_item() -> MenuItem:
    return GroupsMenuItem(_("Groups"), reverse_lazy("open_ams_groups:list"), name="groups", icon_name="pick", order=203)
