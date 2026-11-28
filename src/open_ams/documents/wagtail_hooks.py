# SPDX-License-Identifier: AGPL-3.0-or-later
"""The documents module in the Wagtail admin (D-0138, D-0169): its screens and the "Document batches" menu item."""

from django.urls import include, path, reverse_lazy
from django.utils.translation import gettext_lazy as _
from wagtail import hooks
from wagtail.admin.menu import MenuItem

from open_ams.permissions import can, staff


@hooks.register("register_admin_urls")
def register_urls() -> list:
    return [path("documents-issued/", include("open_ams.documents.urls_staff"))]


class BatchesMenuItem(MenuItem):
    def is_shown(self, request) -> bool:
        return can(staff(request.user), "documents.view_documentbatch")


@hooks.register("register_admin_menu_item")
def register_menu_item() -> MenuItem:
    return BatchesMenuItem(
        _("Document batches"), reverse_lazy("open_ams_documents:batches"), icon_name="doc-full", order=260
    )
