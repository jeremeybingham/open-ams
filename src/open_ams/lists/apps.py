# SPDX-License-Identifier: AGPL-3.0-or-later
from django.apps import AppConfig
from django.utils.translation import gettext_lazy as _


class ListsConfig(AppConfig):
    name = "open_ams.lists"
    label = "lists"
    verbose_name = _("Saved lists")

    def ready(self) -> None:
        from open_ams.lists import actions, merge  # noqa: F401 (the core bulk actions; tags in a merge)
