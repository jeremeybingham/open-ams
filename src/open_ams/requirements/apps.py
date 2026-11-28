# SPDX-License-Identifier: AGPL-3.0-or-later
from django.apps import AppConfig
from django.utils.translation import gettext_lazy as _


class RequirementsConfig(AppConfig):
    name = "open_ams.requirements"
    label = "requirements"
    verbose_name = _("Requirements")

    def ready(self) -> None:
        from open_ams.requirements import (
            checks,  # noqa: F401 (registers the "holds a credential type" eligibility check)
            staff,
        )

        staff.register()  # the credentials panel on the member page
