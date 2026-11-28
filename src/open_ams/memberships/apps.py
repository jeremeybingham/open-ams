# SPDX-License-Identifier: AGPL-3.0-or-later
from django.apps import AppConfig
from django.db.models.signals import post_migrate
from django.utils.translation import gettext_lazy as _


class MembershipsConfig(AppConfig):
    name = "open_ams.memberships"
    label = "memberships"
    verbose_name = _("Memberships")

    def ready(self) -> None:
        from open_ams.memberships import (
            checks,  # noqa: F401 (registers the core eligibility checks and benefit flags)
            install,
            staff,
        )
        from open_ams.portal import PortalPage, register_page

        register_page(
            PortalPage(
                "applications",
                _("Apply"),
                "memberships_portal:apply_list",
                order=20,
                description=_("Apply for a membership and follow your application."),
            )
        )
        staff.register()  # the memberships panel on the member page
        post_migrate.connect(install.on_post_migrate, sender=self, dispatch_uid="open_ams.memberships.types")
