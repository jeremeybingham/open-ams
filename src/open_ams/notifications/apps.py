# SPDX-License-Identifier: AGPL-3.0-or-later
from django.apps import AppConfig
from django.utils.module_loading import autodiscover_modules
from django.utils.translation import gettext_lazy as _


class NotificationsConfig(AppConfig):
    name = "open_ams.notifications"
    label = "notifications"
    verbose_name = _("Notifications")

    def ready(self) -> None:
        from open_ams.notifications import (
            checks,  # noqa: F401 (registers the system checks)
            metrics,  # noqa: F401 (registers its gauges)
            retention,  # noqa: F401 (registers the pruner)
        )

        autodiscover_modules("notifications")  # each app's notifications.py registers its message kinds
