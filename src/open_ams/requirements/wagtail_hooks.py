# SPDX-License-Identifier: AGPL-3.0-or-later
"""The requirements module in the Wagtail admin (D-0138): credential types and evidence kinds under Settings, and
the credential and evidence screens (reached from the member page and the work queue). Every check goes through the
permission service."""

from django.urls import include, path
from django.utils.translation import gettext_lazy as _
from wagtail import hooks
from wagtail.admin.ui.tables import BooleanColumn, Column
from wagtail.admin.viewsets.model import ModelViewSet

from open_ams.permissions.wagtail import ServicePermissionPolicy
from open_ams.requirements.models import CredentialType, EvidenceKind


class CredentialTypeViewSet(ModelViewSet):
    model = CredentialType
    icon = "tag"
    menu_label = _("Credential types")
    add_to_settings_menu = True
    menu_order = 310
    search_fields = ("code", "label")
    list_display = ("label", Column("code", label=_("code")), "kind", BooleanColumn("active"))
    list_filter = ("active", "kind")
    form_fields = ("label", "code", "kind", "description", "order", "active")

    @property
    def permission_policy(self):
        return ServicePermissionPolicy(self.model)


class EvidenceKindViewSet(ModelViewSet):
    model = EvidenceKind
    icon = "tag"
    menu_label = _("Evidence kinds")
    add_to_settings_menu = True
    menu_order = 311
    search_fields = ("code", "label")
    list_display = ("label", Column("code", label=_("code")), BooleanColumn("active"))
    list_filter = ("active",)
    form_fields = ("label", "code", "description", "order", "active")

    @property
    def permission_policy(self):
        return ServicePermissionPolicy(self.model)


@hooks.register("register_admin_viewset")
def register_viewset() -> list[ModelViewSet]:
    return [CredentialTypeViewSet("credential_types"), EvidenceKindViewSet("evidence_kinds")]


@hooks.register("register_admin_urls")
def register_urls() -> list:
    return [path("requirements/", include("open_ams.requirements.urls_staff"))]
