# SPDX-License-Identifier: AGPL-3.0-or-later
from django.apps import AppConfig
from django.utils.translation import gettext_lazy as _


class BackupsConfig(AppConfig):
    name = "open_ams.backups"
    label = "backups"
    verbose_name = _("Backups")

    def ready(self) -> None:
        from open_ams.backups import (
            metrics,  # noqa: F401 (registers its gauges)
            retention,  # noqa: F401 (registers the pruner)
        )
