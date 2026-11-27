# SPDX-License-Identifier: AGPL-3.0-or-later
from django.apps import AppConfig
from django.utils.translation import gettext_lazy as _


class GroupsConfig(AppConfig):
    name = "open_ams.groups"
    label = "groups"
    verbose_name = _("Groups")

    def ready(self) -> None:
        from open_ams.groups import (
            merge,  # noqa: F401 (connects the merge check)
            staff,
        )

        staff.register()  # the groups panel on the member page
