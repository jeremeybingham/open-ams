# SPDX-License-Identifier: AGPL-3.0-or-later
"""Membership types in the Wagtail admin (D-0138): list, add, edit and delete, under Settings. Every check goes
through the permission service (``ServicePermissionPolicy``)."""

from django import forms
from django.utils.translation import gettext_lazy as _
from wagtail import hooks
from wagtail.admin.forms import WagtailAdminModelForm
from wagtail.admin.panels import FieldPanel, FieldRowPanel, InlinePanel, MultiFieldPanel, ObjectList
from wagtail.admin.ui.tables import BooleanColumn, Column
from wagtail.admin.viewsets.model import ModelViewSet

from open_ams.memberships import registry
from open_ams.memberships.models import MembershipType
from open_ams.permissions.wagtail import ServicePermissionPolicy


class MembershipTypeForm(WagtailAdminModelForm):
    benefits = forms.MultipleChoiceField(
        label=_("Benefits"), choices=registry.benefit_choices, widget=forms.CheckboxSelectMultiple, required=False
    )


class MembershipTypeViewSet(ModelViewSet):
    model = MembershipType
    icon = "tag"
    menu_label = _("Membership types")
    add_to_settings_menu = True
    menu_order = 300
    search_fields = ("code", "label")
    list_display = ("label", Column("code", label=_("code")), "holder_kind", "term_rule", BooleanColumn("active"))
    list_filter = ("active", "holder_kind", "term_rule")
    inspect_view_enabled = True

    edit_handler = ObjectList(
        [
            MultiFieldPanel(
                [
                    FieldPanel("label"),
                    FieldPanel("code"),
                    FieldPanel("description"),
                    FieldRowPanel([FieldPanel("active"), FieldPanel("order")]),
                    FieldPanel("holder_kind"),
                ],
                heading=_("Type"),
            ),
            MultiFieldPanel(
                [
                    FieldPanel("term_rule"),
                    FieldPanel("term_months"),
                    FieldRowPanel([FieldPanel("renewal_month"), FieldPanel("renewal_day")]),
                    FieldPanel("grace_days"),
                ],
                heading=_("Terms and grace"),
            ),
            FieldPanel("benefits"),
            InlinePanel(
                "eligibility_checks",
                heading=_("Eligibility checks"),
                label=_("check"),
                help_text=_(
                    "The holder must pass every check to join or renew. Each check uses one setting: a number "
                    "(an age), another membership type, or a code."
                ),
                panels=[FieldPanel("check_key"), FieldPanel("number"), FieldPanel("other_type"), FieldPanel("code")],
            ),
        ],
        base_form_class=MembershipTypeForm,
    )

    @property
    def permission_policy(self):
        return ServicePermissionPolicy(self.model)


@hooks.register("register_admin_viewset")
def register_viewset() -> MembershipTypeViewSet:
    return MembershipTypeViewSet("membership_types")
