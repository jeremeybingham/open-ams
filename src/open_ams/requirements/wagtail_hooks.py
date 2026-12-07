# SPDX-License-Identifier: AGPL-3.0-or-later
"""The requirements module in the Wagtail admin (D-0138): credential types, evidence kinds and requirement rules
(D-0167) under Settings, and the credential, evidence and exemption screens (reached from the member page and the
work queue). Every check goes through the permission service."""

from django import forms
from django.urls import include, path
from django.utils.translation import gettext_lazy as _
from wagtail import hooks
from wagtail.admin.forms import WagtailAdminModelForm
from wagtail.admin.panels import FieldPanel, FieldRowPanel, MultiFieldPanel, ObjectList
from wagtail.admin.ui.tables import Column
from wagtail.admin.viewsets.model import ModelViewSet

from open_ams.core.tables import YesNoColumn
from open_ams.permissions.wagtail import ServicePermissionPolicy
from open_ams.requirements import rules
from open_ams.requirements.models import CredentialType, EvidenceKind, RequirementRule


class CredentialTypeViewSet(ModelViewSet):
    model = CredentialType
    icon = "tag"
    menu_label = _("Credential types")
    add_to_settings_menu = True
    menu_order = 310
    search_fields = ("code", "label")
    list_display = ("label", Column("code", label=_("code")), "kind", YesNoColumn("active"))
    list_filter = ("active", "kind")
    form_fields = ("label", "code", "kind", "description", "reminders_before", "reminders_after", "order", "active")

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
    list_display = ("label", Column("code", label=_("code")), YesNoColumn("active"))
    list_filter = ("active",)
    form_fields = ("label", "code", "description", "order", "active")

    @property
    def permission_policy(self):
        return ServicePermissionPolicy(self.model)


def _rule_type_help() -> str:
    return " ".join(f"{item.label}: {item.help_text}" for item in rules.rule_types().values())


class RequirementRuleForm(WagtailAdminModelForm):
    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        for name in ("evidence_kinds", "membership_types", "exempt_types"):
            if name in self.fields:
                self.fields[name].widget = forms.CheckboxSelectMultiple(choices=self.fields[name].choices)
        if "rule_type" in self.fields:
            self.fields["rule_type"].help_text = _rule_type_help()

    def clean(self):
        data = super().clean()
        kind = rules.rule_types().get(data.get("rule_type"))
        if kind and "evidence_kinds" in kind.needs and not data.get("evidence_kinds"):
            self.add_error("evidence_kinds", _("This rule type needs at least one evidence kind."))
        return data


class RequirementRuleViewSet(ModelViewSet):
    model = RequirementRule
    icon = "tasks"
    menu_label = _("Requirement rules")
    add_to_settings_menu = True
    menu_order = 312
    search_fields = ("code", "label")
    list_display = ("label", Column("code", label=_("code")), "rule_type", "cycle_kind", YesNoColumn("active"))
    list_filter = ("active", "cycle_kind")
    edit_handler = ObjectList(
        [
            MultiFieldPanel(
                [
                    FieldPanel("label"),
                    FieldPanel("code"),
                    FieldPanel("description"),
                    FieldRowPanel([FieldPanel("active"), FieldPanel("order")]),
                ],
                heading=_("Rule"),
            ),
            MultiFieldPanel(
                [
                    FieldPanel("rule_type"),
                    FieldPanel("hours"),
                    FieldPanel("evidence_kinds"),
                    FieldRowPanel([FieldPanel("credential_type"), FieldPanel("region")]),
                    FieldPanel("valid_months"),
                ],
                heading=_("What it asks for"),
            ),
            MultiFieldPanel(
                [
                    FieldPanel("cycle_kind"),
                    FieldRowPanel([FieldPanel("cycle_months"), FieldPanel("cycle_starts_on")]),
                    FieldPanel("new_member_days"),
                    FieldPanel("window_counts_for_next_cycle"),
                ],
                heading=_("Cycles"),
            ),
            MultiFieldPanel(
                [FieldPanel("membership_types"), FieldPanel("exempt_types")],
                heading=_("Who it applies to"),
            ),
            MultiFieldPanel(
                [
                    FieldRowPanel([FieldPanel("reminders_before"), FieldPanel("reminders_after")]),
                    FieldRowPanel([FieldPanel("suspend_after_days"), FieldPanel("terminate_after_days")]),
                ],
                heading=_("Reminders and sanctions"),
            ),
        ],
        base_form_class=RequirementRuleForm,
    )

    @property
    def permission_policy(self):
        return ServicePermissionPolicy(self.model)


@hooks.register("register_admin_viewset")
def register_viewset() -> list[ModelViewSet]:
    return [
        CredentialTypeViewSet("credential_types"),
        EvidenceKindViewSet("evidence_kinds"),
        RequirementRuleViewSet("requirement_rules"),
    ]


@hooks.register("register_admin_urls")
def register_urls() -> list:
    return [path("requirements/", include("open_ams.requirements.urls_staff"))]
