# SPDX-License-Identifier: AGPL-3.0-or-later
from django.apps import AppConfig
from django.utils.translation import gettext_lazy as _


class AccountsConfig(AppConfig):
    name = "open_ams.accounts"
    label = "accounts"
    verbose_name = _("Logins")

    def ready(self) -> None:
        from open_ams.accounts import (
            signals,  # noqa: F401 (the session clock)
            staff,
        )

        staff.register()  # the login panel on the member page
