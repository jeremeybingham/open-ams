# SPDX-License-Identifier: AGPL-3.0-or-later
"""The work queue in the Wagtail admin (D-0069, D-0138): its URL, a menu item for staff who see any source, and the
open counts by kind on the dashboard."""

from django.urls import include, path, reverse_lazy
from django.utils.translation import gettext_lazy as _
from wagtail import hooks
from wagtail.admin.menu import MenuItem
from wagtail.admin.ui.components import Component

from open_ams.attention.core import open_counts, source, visible_sources
from open_ams.permissions import staff


@hooks.register("register_admin_urls")
def register_urls() -> list:
    return [path("attention/", include("open_ams.attention.urls_staff"))]


class QueueMenuItem(MenuItem):
    def is_shown(self, request) -> bool:
        return bool(visible_sources(staff(request.user)))


@hooks.register("register_admin_menu_item")
def register_menu_item() -> MenuItem:
    return QueueMenuItem(_("Needs attention"), reverse_lazy("open_ams_attention:queue"), icon_name="warning", order=150)


class QueuePanel(Component):
    name = "needs_attention"
    template_name = "attention/staff/home_panel.html"
    order = 50

    def get_context_data(self, parent_context):
        context = super().get_context_data(parent_context)
        counts = open_counts(staff(parent_context["request"].user))
        context["counts"] = [(kind, source(kind).label, n) for kind, n in counts.items() if n]
        return context


@hooks.register("construct_homepage_panels")
def add_panel(request, panels) -> None:
    if visible_sources(staff(request.user)):
        panels.append(QueuePanel())
