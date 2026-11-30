# SPDX-License-Identifier: AGPL-3.0-or-later
from django.apps import AppConfig
from django.utils.translation import gettext_lazy as _


class DirectoryConfig(AppConfig):
    name = "open_ams.directory"
    label = "directory"
    verbose_name = _("Member directory")

    def ready(self) -> None:
        from open_ams.directory import (
            access,  # noqa: F401 (scopes and grants)
            catalogue,  # noqa: F401 (the opt-out field on people)
            portal,
            staff,
        )

        portal.register()
        staff.register()
