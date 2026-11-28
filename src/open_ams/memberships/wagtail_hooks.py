# SPDX-License-Identifier: AGPL-3.0-or-later
"""The memberships module in the Wagtail admin (D-0138): membership types, status labels and status change reasons
under Settings; the lifecycle screens (a membership's status, batches) and the batches menu item. Every check goes
through the permission service (``ServicePermissionPolicy``, ``can``)."""

from django import forms
from django.urls import include, path, reverse_lazy
from django.utils.translation import gettext_lazy as _
from wagtail import hooks
from wagtail.admin.forms import WagtailAdminModelForm
from wagtail.admin.menu import MenuItem
from wagtail.admin.panels import FieldPanel, FieldRowPanel, InlinePanel, MultiFieldPanel, ObjectList
from wagtail.admin.ui.tables import BooleanColumn, Column
from wagtail.admin.viewsets.model import ModelViewSet

from open_ams.memberships import registry
from open_ams.memberships.models import MembershipType, StatusLabel, StatusReason
from open_ams.permissions import can, staff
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


class FixedRowsPolicy(ServicePermissionPolicy):
    """Rows made by migration, one per fixed state: staff edit them, never add or delete one."""

    def user_has_permission(self, user, action):
        return action not in ("add", "delete") and super().user_has_permission(user, action)


class StatusLabelViewSet(ModelViewSet):
    model = StatusLabel
    icon = "tag"
    menu_label = _("Membership status labels")
    add_to_settings_menu = True
    menu_order = 301
    list_display = ("label", Column("status", label=_("status")))
    form_fields = ("label",)

    @property
    def permission_policy(self):
        return FixedRowsPolicy(self.model)


class StatusReasonViewSet(ModelViewSet):
    model = StatusReason
    icon = "tag"
    menu_label = _("Status change reasons")
    add_to_settings_menu = True
    menu_order = 302
    search_fields = ("code", "label")
    list_display = ("label", Column("code", label=_("code")), BooleanColumn("active"))
    list_filter = ("active",)
    form_fields = ("label", "code", "order", "active")

    @property
    def permission_policy(self):
        return ServicePermissionPolicy(self.model)


@hooks.register("register_admin_viewset")
def register_viewset() -> list[ModelViewSet]:
    return [
        MembershipTypeViewSet("membership_types"),
        StatusLabelViewSet("membership_status_labels"),
        StatusReasonViewSet("membership_status_reasons"),
    ]


@hooks.register("register_admin_urls")
def register_urls() -> list:
    return [path("memberships/", include("open_ams.memberships.urls_staff"))]


class BatchesMenuItem(MenuItem):
    def is_shown(self, request) -> bool:
        return can(staff(request.user), "memberships.view_membershipbatch")


@hooks.register("register_admin_menu_item")
def register_menu_item() -> MenuItem:
    return BatchesMenuItem(
        _("Membership batches"), reverse_lazy("open_ams_memberships:batches"), icon_name="tasks", order=250
    )
