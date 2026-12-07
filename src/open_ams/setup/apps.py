# SPDX-License-Identifier: AGPL-3.0-or-later
from django.apps import AppConfig
from django.db.models.signals import post_migrate
from django.utils.translation import gettext_lazy as _


class SetupConfig(AppConfig):
    name = "open_ams.setup"
    label = "setup"
    verbose_name = _("First-run setup")

    def ready(self) -> None:
        from open_ams.setup import service

        # Listed last in INSTALLED_APPS, so the starter roles and every app's tables are in place when it runs.
        post_migrate.connect(service.on_post_migrate, sender=self, dispatch_uid="open_ams.setup")
