# SPDX-License-Identifier: AGPL-3.0-or-later
from django.apps import AppConfig
from django.db.models.signals import post_migrate
from django.utils.module_loading import autodiscover_modules
from django.utils.translation import gettext_lazy as _


class PermissionsConfig(AppConfig):
    name = "open_ams.permissions"
    label = "permissions"
    verbose_name = _("Permissions")

    def ready(self) -> None:
        from open_ams.permissions import checks  # noqa: F401  (register the system check)
        from open_ams.permissions.roles import on_post_migrate

        autodiscover_modules("access")  # each app's access.py registers rules, scopes and starter-role grants
        # Sent once per app after migrate; Django creates each app's permissions in the same signal, so running on
        # every app's signal installs grants as soon as their permissions exist.
        post_migrate.connect(on_post_migrate, dispatch_uid="open_ams.permissions.starter_roles")
