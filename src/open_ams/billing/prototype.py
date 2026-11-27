# SPDX-License-Identifier: AGPL-3.0-or-later
"""The mocked bill run of the staff-shell prototype (#22, D-0120): the screens of a bill run inside the Wagtail admin,
with no billing behind them.

Everything here is invented and nothing is stored: the three dues lines and their amounts are constants, every person
with a member number gets one invoice, and "issuing" only moves a progress bar (kept in the session) so the progress
screen can be tried with htmx (D-0017). The real bill run (07-money.md, 5.7) replaces this module in v0.3.

Only superusers see it: ``PROTOTYPE_PERMISSION`` is not a permission any role holds.
"""

import datetime
import time
from decimal import Decimal
from typing import Any

from django import forms
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Count, Exists, OuterRef, Q
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from django.views.generic import TemplateView
from wagtail.admin.views.generic.base import WagtailAdminTemplateMixin

from open_ams.people.models import Address, EmailAddress, Person
from open_ams.permissions import can, scoped, staff

PROTOTYPE_PERMISSION = "billing.use_bill_run_prototype"
# Invented dues lines: (label, amount). Money is Decimal (D-0021).
MOCK_LINES = (
    (_("Local dues"), Decimal("250.00")),
    (_("State dues"), Decimal("185.00")),
    (_("National dues"), Decimal("156.00")),
)
INVOICES_PER_SECOND = 2500  # how fast the mocked issue "runs"
SESSION_KEY = "open_ams_bill_run_prototype"


def _check(request: HttpRequest) -> None:
    if not can(staff(request.user), PROTOTYPE_PERMISSION):
        raise PermissionDenied


class BillRunForm(forms.Form):
    year = forms.IntegerField(label=_("Dues year"), min_value=2000, max_value=2100)
    issue_date = forms.DateField(label=_("Issue date"), widget=forms.DateInput(attrs={"type": "date"}))
    due_date = forms.DateField(label=_("Due date"), widget=forms.DateInput(attrs={"type": "date"}))

    def clean(self) -> dict[str, Any]:
        data = super().clean()
        if data.get("issue_date") and data.get("due_date") and data["due_date"] < data["issue_date"]:
            self.add_error("due_date", _("The due date is before the issue date."))
        return data


class _PrototypeView(WagtailAdminTemplateMixin, TemplateView):
    header_icon = "doc-full"

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        _check(request)
        return super().dispatch(request, *args, **kwargs)

    def get_breadcrumbs_items(self) -> list[dict[str, Any]]:
        return [
            {"url": reverse("wagtailadmin_home"), "label": _("Home")},
            {"url": reverse("open_ams_billing:start"), "label": _("Bill run (prototype)")},
            {"url": "", "label": self.get_page_title()},
        ]


class StartView(_PrototypeView):
    """Step 1: choose the term and the dates."""

    page_title = _("New bill run")
    template_name = "billing/prototype/start.html"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        today = datetime.date.today()
        initial = {"year": today.year + 1, "issue_date": today, "due_date": today + datetime.timedelta(days=30)}
        form = BillRunForm(self.request.GET) if "year" in self.request.GET else BillRunForm(initial=initial)
        context["form"] = form
        return context

    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        if "year" in request.GET:
            form = BillRunForm(request.GET)
            if form.is_valid():
                return redirect(f"{reverse('open_ams_billing:draft')}?{request.GET.urlencode()}")
        return super().get(request, *args, **kwargs)


def _billed(request: HttpRequest) -> Any:
    """The people the mocked run bills: everyone with a member number the user may see."""
    people = scoped(staff(request.user), "people", Person.objects.filter(member_number__isnull=False))
    has_email = Exists(EmailAddress.objects.filter(person=OuterRef("pk")))
    has_address = Exists(Address.objects.filter(person=OuterRef("pk"), no_mail=False))
    return people.annotate(has_email=has_email, has_address=has_address).order_by("family_name", "given_name", "pk")


class DraftView(_PrototypeView):
    """Step 2: review the draft: totals, exceptions and every invoice, then confirm and issue (D-0036)."""

    page_title = _("Review the draft bill run")
    template_name = "billing/prototype/draft.html"

    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        self.form = BillRunForm(request.GET)
        if not self.form.is_valid():
            return redirect("open_ams_billing:start")
        return super().get(request, *args, **kwargs)

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        billed = _billed(self.request)
        counts = billed.aggregate(
            invoices=Count("pk"),
            no_email=Count("pk", filter=Q(has_email=False)),
            no_address=Count("pk", filter=Q(has_address=False)),
        )
        per_invoice = sum(amount for _label, amount in MOCK_LINES)
        page = Paginator(billed, 50).get_page(self.request.GET.get("p"))
        query = self.request.GET.copy()
        query.pop("p", None)
        context.update(
            data=self.form.cleaned_data,
            counts=counts,
            lines=[
                {"label": label, "amount": amount, "count": counts["invoices"], "total": amount * counts["invoices"]}
                for label, amount in MOCK_LINES
            ],
            per_invoice=per_invoice,
            total=per_invoice * counts["invoices"],
            page=page,
            elided=page.paginator.get_elided_page_range(page.number),
            query=query.urlencode(),
        )
        return context

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        if request.POST.get("confirmed") != "yes":
            self.form = BillRunForm(request.GET)
            if not self.form.is_valid():
                return redirect("open_ams_billing:start")
            context = self.get_context_data(confirm_error=_("Tick the box to confirm you have checked the batch."))
            return self.render_to_response(context)
        request.session[SESSION_KEY] = {"total": _billed(request).count(), "started": time.time()}
        return redirect("open_ams_billing:progress")


def _progress(request: HttpRequest) -> dict[str, Any]:
    run = request.session.get(SESSION_KEY)
    if not run:
        return {"total": 0, "done": 0, "percent": 100, "finished": True}
    total = run["total"]
    done = min(total, int((time.time() - run["started"]) * INVOICES_PER_SECOND))
    percent = 100 if total == 0 else done * 100 // total
    return {"total": total, "done": done, "percent": percent, "finished": done >= total}


class ProgressView(_PrototypeView):
    """Step 3: the mocked issue. htmx polls the fragment every second until it reports the run finished."""

    page_title = _("Issuing the bill run")
    template_name = "billing/prototype/progress.html"

    def get_template_names(self) -> list[str]:
        if self.request.headers.get("HX-Request"):
            return ["billing/prototype/progress_fragment.html"]
        return [self.template_name]

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context["progress"] = _progress(self.request)
        return context
