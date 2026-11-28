# SPDX-License-Identifier: AGPL-3.0-or-later
"""The work queue in the Wagtail admin (D-0069, D-0138): its URL and a menu item for staff who see any source. The
open counts by kind are a tile on the staff dashboard (``open_ams.reports.dashboard``, D-0175)."""

from django.urls import include, path, reverse_lazy
from django.utils.translation import gettext_lazy as _
from wagtail import hooks
from wagtail.admin.menu import MenuItem

from open_ams.attention.core import visible_sources
from open_ams.permissions import staff


@hooks.register("register_admin_urls")
def register_urls() -> list:
    return [path("attention/", include("open_ams.attention.urls_staff"))]


class QueueMenuItem(MenuItem):
    def is_shown(self, request) -> bool:
        return bool(visible_sources(staff(request.user)))


@hooks.register("register_admin_menu_item")
def register_menu_item() -> MenuItem:
    return QueueMenuItem(_("Needs attention"), reverse_lazy("open_ams_attention:queue"), icon_name="warning", order=150)
