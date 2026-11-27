# SPDX-License-Identifier: AGPL-3.0-or-later
from django.apps import AppConfig
from django.utils.module_loading import autodiscover_modules
from django.utils.translation import gettext_lazy as _


class DemoConfig(AppConfig):
    name = "open_ams.demo"
    label = "demo"
    verbose_name = _("Demo data")

    def ready(self) -> None:
        autodiscover_modules("demo")  # each app's demo.py registers its step, in INSTALLED_APPS order
