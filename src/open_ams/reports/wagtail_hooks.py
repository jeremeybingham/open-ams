# SPDX-License-Identifier: AGPL-3.0-or-later
"""The reports module in the Wagtail admin (D-0138, D-0171): the "Reports" menu item and screens. Every check goes
through the permission service."""

from django.urls import include, path, reverse_lazy
from django.utils.translation import gettext_lazy as _
from wagtail import hooks
from wagtail.admin.menu import MenuItem

from open_ams.permissions import can, staff


@hooks.register("register_admin_urls")
def register_urls() -> list:
    return [path("reports/", include("open_ams.reports.urls_staff"))]


class ReportsMenuItem(MenuItem):
    def is_shown(self, request) -> bool:
        return can(staff(request.user), "reports.view_report")


@hooks.register("register_admin_menu_item")
def register_menu_item() -> MenuItem:
    return ReportsMenuItem(_("Reports"), reverse_lazy("open_ams_reports:index"), icon_name="table", order=245)
