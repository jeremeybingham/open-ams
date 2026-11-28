# SPDX-License-Identifier: AGPL-3.0-or-later
from django.apps import AppConfig
from django.utils.module_loading import autodiscover_modules
from django.utils.translation import gettext_lazy as _


class AttentionConfig(AppConfig):
    name = "open_ams.attention"
    label = "attention"
    verbose_name = _("Needs attention")

    def ready(self) -> None:
        from open_ams.attention import (
            access,  # noqa: F401 (grants the job-problems permission)
            jobs,  # noqa: F401 (registers the failed and stuck jobs sources)
            metrics,  # noqa: F401 (registers the gauge)
        )

        autodiscover_modules("attention")  # each app's attention.py registers its queue sources
