# SPDX-License-Identifier: AGPL-3.0-or-later
from django.apps import AppConfig
from django.db.models.signals import post_migrate
from django.utils.translation import gettext_lazy as _


class WebsiteConfig(AppConfig):
    name = "open_ams.website"
    label = "website"
    verbose_name = _("Website")

    def ready(self) -> None:
        from open_ams.website import cache, retention  # noqa: F401 (retention registers the form submissions pruner)
        from open_ams.website.roles import on_post_migrate

        # After the starter roles' own handler (open_ams.permissions comes first in INSTALLED_APPS).
        post_migrate.connect(on_post_migrate, dispatch_uid="open_ams.website.page_rights")
        cache.connect()  # empty the page cache when what pages show changes (#132)
