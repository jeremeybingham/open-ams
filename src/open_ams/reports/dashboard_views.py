# SPDX-License-Identifier: AGPL-3.0-or-later
"""The staff dashboard in the Wagtail admin (D-0074, D-0175): the panel on the admin home page and the screen where each
staff user hides, reorders and adds their tiles. A user only ever changes their own layout."""

from typing import Any, ClassVar

from django.contrib import messages
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy
from django.views.generic import TemplateView
from wagtail.admin.ui.components import Component
from wagtail.admin.views.generic.base import WagtailAdminTemplateMixin

from open_ams.reports import dashboard, service


class DashboardPanel(Component):
    name = "dashboard"
    template_name = "reports/dashboard/panel.html"
    order = 5

    class Media:
        css: ClassVar[dict] = {"all": ["people/staff.css", "reports/reports.css", "reports/dashboard.css"]}

    def get_context_data(self, parent_context):
        context = super().get_context_data(parent_context)
        context["tiles"] = dashboard.render(parent_context["request"])
        return context


class ArrangeView(WagtailAdminTemplateMixin, TemplateView):
    template_name = "reports/dashboard/arrange.html"
    page_title = gettext_lazy("Arrange your dashboard")

    def get_breadcrumbs_items(self) -> list[dict[str, Any]]:
        return [*self.breadcrumbs_items, {"url": "", "label": self.get_page_title()}]

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        entries = dashboard.entries(self.request.user)
        shown = {e.id for e in entries if not e.hidden}
        context["entries"] = entries
        context["reports"] = [
            r for r in service.visible_reports(self.request.user) if f"{dashboard.REPORT_PREFIX}{r.pk}" not in shown
        ]
        return context

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        action, item = request.POST.get("action", ""), request.POST.get("item", "")
        if dashboard.change(request.user, action, item):
            if action == "add":
                messages.success(request, _("The report is on your dashboard."))
        else:
            messages.error(request, _("That did not change your dashboard."))
        if request.POST.get("next") == "report" and item.isdigit():
            return redirect("open_ams_reports:report", int(item))
        return redirect("open_ams_reports:dashboard")
