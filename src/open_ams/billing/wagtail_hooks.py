# SPDX-License-Identifier: AGPL-3.0-or-later
"""The mocked bill run in the Wagtail admin (prototype, #22): its URLs and a menu item only superusers see."""

from django.urls import include, path, reverse_lazy
from django.utils.translation import gettext_lazy as _
from wagtail import hooks
from wagtail.admin.menu import MenuItem

from open_ams.billing.prototype import PROTOTYPE_PERMISSION
from open_ams.permissions import can, staff


@hooks.register("register_admin_urls")
def register_urls() -> list:
    return [path("billing/", include("open_ams.billing.urls_staff"))]


class BillRunMenuItem(MenuItem):
    def is_shown(self, request) -> bool:
        return can(staff(request.user), PROTOTYPE_PERMISSION)


@hooks.register("register_admin_menu_item")
def register_menu_item() -> MenuItem:
    return BillRunMenuItem(
        _("Bill run (prototype)"), reverse_lazy("open_ams_billing:start"), icon_name="doc-full", order=300
    )
