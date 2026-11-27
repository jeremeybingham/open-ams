# SPDX-License-Identifier: AGPL-3.0-or-later
from django.apps import AppConfig
from django.utils.translation import gettext_lazy as _


class PortalConfig(AppConfig):
    name = "open_ams.portal"
    label = "portal"
    verbose_name = _("Member portal")

    def ready(self) -> None:
        from open_ams.portal.registry import PortalPage, register_page

        register_page(PortalPage("home", _("Home"), "portal:home", order=0))
        register_page(PortalPage("profile", _("Profile"), "portal:profile", order=10))
