# SPDX-License-Identifier: AGPL-3.0-or-later
"""Staff screens for API clients (D-0107, D-0172): the clients with their state and last call, a new client (its
token shown once), a client's access, scopes, limit and expiry, revoking it, and its latest calls. Every check goes
through the permission service."""

import datetime
from typing import Any

from django import forms
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Max, Q
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import redirect
from django.template.response import TemplateResponse
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy
from django.views.decorators.http import require_POST
from django.views.generic import TemplateView
from wagtail.admin.views.generic.base import WagtailAdminTemplateMixin

from open_ams.api import resources, service
from open_ams.api.models import ApiClient
from open_ams.permissions import Actor, can, staff
from open_ams.permissions import service as permission_service

VIEW, ADD, CHANGE = "api.view_apiclient", "api.add_apiclient", "api.change_apiclient"
CALLS_SHOWN = 50


def _require(request: HttpRequest, *permissions: str) -> None:
    subject = staff(request.user)
    if not all(can(subject, p) for p in permissions):
        raise PermissionDenied


def _client(pk: int) -> ApiClient:
    found = ApiClient.objects.filter(pk=pk).first()
    if found is None:
        raise Http404
    return found


def scope_choices() -> list[tuple[str, str]]:
    """The record scopes a token may be limited to: those that list API clients."""
    return [
        (scope.key, str(scope.label))
        for scope in permission_service.scopes.values()
        if Actor.API_CLIENT in scope.actors
    ]


class ClientForm(forms.ModelForm):
    expires_on = forms.DateField(
        label=gettext_lazy("Expires on"),
        required=False,
        widget=forms.DateInput(attrs={"type": "date"}),
        help_text=gettext_lazy("The token stops working at the start of this day (UTC). Empty: it does not expire."),
    )
    record_scopes = forms.MultipleChoiceField(
        label=gettext_lazy("Only these records"),
        required=False,
        widget=forms.CheckboxSelectMultiple,
        help_text=gettext_lazy("None ticked: every record of the resources it may read."),
    )

    class Meta:
        model = ApiClient
        fields = ("name", "description", "published_reports", "rate_limit")
        widgets = {  # noqa: RUF012
            "description": forms.Textarea(attrs={"rows": 2}),
            "published_reports": forms.CheckboxSelectMultiple,
        }

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.fields["published_reports"].label = _("Published reports it may fetch")
        if not self.fields["published_reports"].queryset.exists():
            del self.fields["published_reports"]
        self.fields["record_scopes"].choices = scope_choices()
        if not self.fields["record_scopes"].choices:
            del self.fields["record_scopes"]
        access = self.instance.access or {}
        for item in resources.resources():
            levels = [("", _("No access")), *((level, resources.LEVEL_LABELS[level]) for level in item.levels())]
            self.fields[f"access_{item.key}"] = forms.ChoiceField(
                label=item.label, choices=levels, required=False, initial=access.get(item.key, "")
            )
        if self.instance.pk:
            if self.instance.expires_at:
                self.initial["expires_on"] = self.instance.expires_at.date()
            if "record_scopes" in self.fields:
                self.initial["record_scopes"] = self.instance.record_scopes

    def access_fields(self) -> list:
        return [self[f"access_{item.key}"] for item in resources.resources()]

    def apply(self, client: ApiClient) -> None:
        client.access = {
            item.key: self.cleaned_data[f"access_{item.key}"]
            for item in resources.resources()
            if self.cleaned_data.get(f"access_{item.key}")
        }
        client.record_scopes = list(self.cleaned_data.get("record_scopes") or [])
        day = self.cleaned_data.get("expires_on")
        client.expires_at = datetime.datetime.combine(day, datetime.time.min, tzinfo=datetime.UTC) if day else None


class _StaffView(WagtailAdminTemplateMixin, TemplateView):
    header_icon = "link"
    permissions: tuple[str, ...] = (VIEW,)

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        _require(request, *self.permissions)
        return super().dispatch(request, *args, **kwargs)

    def get_breadcrumbs_items(self) -> list[dict[str, Any]]:
        return [
            {"url": reverse("wagtailadmin_home"), "label": gettext_lazy("Home")},
            *self.trail(),
            {"url": "", "label": self.get_page_title()},
        ]

    def trail(self) -> list[dict[str, Any]]:
        return [{"url": reverse("open_ams_api:index"), "label": gettext_lazy("API clients")}]


class IndexView(_StaffView):
    template_name = "api/staff/index.html"
    page_title = gettext_lazy("API clients")

    def trail(self) -> list[dict[str, Any]]:
        return []

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        day_ago = timezone.now() - datetime.timedelta(days=1)
        clients = ApiClient.objects.annotate(
            last_call=Max("calls__at"), calls_today=Count("calls", filter=Q(calls__at__gte=day_ago))
        )
        context.update(clients=clients, can_add=can(staff(self.request.user), ADD))
        return context


class NewView(_StaffView):
    template_name = "api/staff/edit.html"
    page_title = gettext_lazy("New API client")
    permissions = (VIEW, ADD)

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context.setdefault(
            "form", ClientForm(initial={"rate_limit": ApiClient._meta.get_field("rate_limit").default()})
        )
        return context

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        form = ClientForm(request.POST)
        if not form.is_valid():
            return self.render_to_response(self.get_context_data(form=form))
        draft = ApiClient()
        form.apply(draft)
        client, token = service.create_client(
            request.user,
            name=form.cleaned_data["name"],
            description=form.cleaned_data["description"],
            rate_limit=form.cleaned_data["rate_limit"],
            access=draft.access,
            record_scopes=draft.record_scopes,
            expires_at=draft.expires_at,
        )
        client.published_reports.set(form.cleaned_data.get("published_reports") or [])
        # The token is on this page only: it is not stored and the page is not kept in caches.
        response = TemplateResponse(
            request,
            "api/staff/token.html",
            {**self.get_context_data(), "client": client, "token": token, "page_title": _("Token")},
        )
        response["Cache-Control"] = "no-store"
        return response


class ClientView(_StaffView):
    template_name = "api/staff/client.html"

    def get_page_title(self) -> str:
        return str(self.client)

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        self.client = _client(kwargs["pk"])
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        may_change = can(staff(self.request.user), CHANGE)
        if may_change:
            context.setdefault("form", ClientForm(instance=self.client))
        labels = dict(scope_choices())
        context.update(
            client=self.client,
            can_change=may_change,
            access=[
                (r.label, resources.LEVEL_LABELS.get(self.client.access.get(r.key))) for r in resources.resources()
            ],
            scopes=[labels.get(key, key) for key in self.client.record_scopes],
            published=self.client.published_reports.order_by("key"),
            calls=self.client.calls.order_by("-at")[:CALLS_SHOWN],
        )
        return context

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        _require(request, CHANGE)
        form = ClientForm(request.POST, instance=self.client)
        if not form.is_valid():
            return self.render_to_response(self.get_context_data(form=form))
        client = form.save(commit=False)
        form.apply(client)
        client.save()
        form.save_m2m()
        messages.success(request, _("The API client was saved."))
        return redirect("open_ams_api:client", pk=client.pk)


@require_POST
def revoke(request: HttpRequest, pk: int) -> HttpResponse:
    _require(request, VIEW, CHANGE)
    client = _client(pk)
    service.revoke(client)
    messages.success(request, _("The token was revoked. Calls with it are refused from now on."))
    return redirect("open_ams_api:client", pk=client.pk)
