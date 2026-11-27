# SPDX-License-Identifier: AGPL-3.0-or-later
from django.apps import AppConfig
from django.utils.translation import gettext_lazy as _


class HistoryConfig(AppConfig):
    name = "open_ams.history"
    label = "history"
    verbose_name = _("Change history")

    def ready(self) -> None:
        from open_ams.history import retention, signals  # noqa: F401  (connect login signals, register the pruner)
