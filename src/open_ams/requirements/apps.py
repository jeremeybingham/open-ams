# SPDX-License-Identifier: AGPL-3.0-or-later
from django.apps import AppConfig
from django.utils.translation import gettext_lazy as _


class RequirementsConfig(AppConfig):
    name = "open_ams.requirements"
    label = "requirements"
    verbose_name = _("Requirements")

    def ready(self) -> None:
        from open_ams.portal import PortalPage, register_page
        from open_ams.requirements import (
            checks,  # noqa: F401 (registers the "holds a credential type" eligibility check)
            evidence,  # noqa: F401 (removes an evidence record's file with it)
            staff,
        )

        register_page(
            PortalPage(
                "learning",
                _("My learning"),
                "requirements_portal:evidence_list",
                order=30,
                description=_("Your courses and hours, and evidence of courses you took elsewhere."),
            )
        )
        staff.register()  # the credentials and evidence panels on the member page
