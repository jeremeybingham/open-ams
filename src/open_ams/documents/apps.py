# SPDX-License-Identifier: AGPL-3.0-or-later
from django.apps import AppConfig
from django.utils.translation import gettext_lazy as _


class DocumentsConfig(AppConfig):
    name = "open_ams.documents"
    label = "documents"
    verbose_name = _("Letters and certificates")

    def ready(self) -> None:
        from open_ams.documents import (
            kinds,  # noqa: F401 (the core kinds and good-standing checks)
            service,  # noqa: F401 (removes a document's file with it)
            staff,
        )
        from open_ams.portal import PortalPage, register_page

        register_page(
            PortalPage(
                "documents",
                _("My documents"),
                "documents_portal:list",
                order=40,
                description=_("Letters of good standing and certificates, as PDF files."),
            )
        )
        staff.register()
