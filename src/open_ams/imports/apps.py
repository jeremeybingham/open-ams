# SPDX-License-Identifier: AGPL-3.0-or-later
from django.apps import AppConfig
from django.utils.module_loading import autodiscover_modules
from django.utils.translation import gettext_lazy as _


class ImportsConfig(AppConfig):
    name = "open_ams.imports"
    label = "imports"
    verbose_name = _("Imports")

    def ready(self) -> None:
        from open_ams.imports import retention  # noqa: F401  (register the pruner)

        autodiscover_modules("imports")  # each app's imports.py registers its importers and ready-made mappings
