# SPDX-License-Identifier: AGPL-3.0-or-later
from django.apps import AppConfig
from django.db.models.signals import post_migrate
from django.utils.translation import gettext_lazy as _


class ReportsConfig(AppConfig):
    name = "open_ams.reports"
    label = "reports"
    verbose_name = _("Reports")

    def ready(self) -> None:
        from open_ams.reports import access, checks, metrics  # noqa: F401 (grants, the upgrade check, the gauge)

        post_migrate.connect(checks.on_post_migrate, sender=self, dispatch_uid="open_ams.reports.check")
