# SPDX-License-Identifier: AGPL-3.0-or-later
from django.apps import AppConfig
from django.utils.translation import gettext_lazy as _


class StaffworkConfig(AppConfig):
    name = "open_ams.staffwork"
    label = "staffwork"
    verbose_name = _("Notes and tasks")

    def ready(self) -> None:
        from open_ams.staffwork import (
            links,
            merge,  # noqa: F401 (connects the merge hook)
            search,
            staff,
        )

        links.register_core()  # people and organizations can be linked to a task
        search.register_core()  # the people, organizations and groups search providers
        staff.register()  # the notes and tasks panels on the member and organization pages
