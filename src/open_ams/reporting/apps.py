# SPDX-License-Identifier: AGPL-3.0-or-later
from django.apps import AppConfig
from django.utils.module_loading import autodiscover_modules
from django.utils.translation import gettext_lazy as _


class ReportingConfig(AppConfig):
    name = "open_ams.reporting"
    label = "reporting"
    verbose_name = _("Reporting")

    def ready(self) -> None:
        from open_ams.reporting import checks  # noqa: F401  (register the system checks)

        autodiscover_modules("catalogue")  # each app's catalogue.py registers its sources
