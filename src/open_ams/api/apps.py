# SPDX-License-Identifier: AGPL-3.0-or-later
from django.apps import AppConfig
from django.utils.translation import gettext_lazy as _


class ApiConfig(AppConfig):
    name = "open_ams.api"
    label = "api"
    verbose_name = _("API")

    def ready(self) -> None:
        from open_ams.api import access, resources, retention  # noqa: F401 (grants, the core resources, the pruner)
