# SPDX-License-Identifier: AGPL-3.0-or-later
"""Staff screens of published reports (D-0081, D-0173): publishing a report or saved list, its settings, secret URL,
webhook targets, runs and pushes, taking it over and unpublishing. Everything needs ``reports.publish_report``.
"""

from typing import Any

from django import forms
from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy
from django.views.decorators.http import require_POST

from open_ams.lists import service as lists
from open_ams.permissions import Subject, can, staff
from open_ams.reports import publishing, service, webhooks
from open_ams.reports.models import DeliveryState, Publication, WebhookDelivery
from open_ams.reports.views import _StaffView

PUBLISH = publishing.PUBLISH


def _require(request: HttpRequest) -> Subject:
    subject = staff(request.user)
    if not can(subject, PUBLISH):
        raise PermissionDenied
    return subject


def _publication(pk: int) -> Publication:
    found = Publication.objects.select_related("report", "saved_list", "publisher").filter(pk=pk).first()
    if found is None:
        raise Http404
    return found


class PublicationForm(forms.ModelForm):
    class Meta:
        model = Publication
        fields = ("key", "max_age_minutes", "keep_runs", "keep_days")


class IndexView(_StaffView):
    template_name = "reports/staff/published.html"
    page_title = gettext_lazy("Published reports")

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        _require(request)
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context["items"] = Publication.objects.select_related("report", "saved_list", "publisher").order_by("key")
        return context


class NewView(_StaffView):
    """Publish the report (``?report=``) or saved list (``?list=``) the staff member can open."""

    template_name = "reports/staff/publish.html"
    page_title = gettext_lazy("Publish")

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        _require(request)
        self.report = self.saved_list = None
        source = request.GET if request.method == "GET" else request.POST
        if source.get("report"):
            self.report = service.visible_reports(request.user).filter(pk=source.get("report")).first()
        elif source.get("list"):
            self.saved_list = lists.visible_lists(request.user).filter(pk=source.get("list")).first()
        if self.report is None and self.saved_list is None:
            raise Http404
        self.form = PublicationForm(request.POST or None)
        return super().dispatch(request, *args, **kwargs)

    def get_page_title(self) -> str:
        return _("Publish %(name)s") % {"name": (self.report or self.saved_list).name}

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        if self.form.is_valid():
            try:
                with transaction.atomic():
                    pub = publishing.publish(
                        request.user, report=self.report, saved_list=self.saved_list, **self.form.cleaned_data
                    )
            except ValidationError as error:
                self.form.add_error(None, error)
            else:
                messages.success(request, _("Published. Give an API client access to it on the client's page."))
                return redirect("open_ams_reports:publication", pub.pk)
        return self.get(request, *args, **kwargs)

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context.update(form=self.form, report=self.report, saved_list=self.saved_list)
        return context


class PublicationView(_StaffView):
    template_name = "reports/staff/publication.html"

    def trail(self) -> list[dict[str, Any]]:
        return [
            *super().trail(),
            {"url": reverse("open_ams_reports:published"), "label": gettext_lazy("Published reports")},
        ]

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        _require(request)
        self.object = _publication(kwargs["pk"])
        self.form = PublicationForm(request.POST or None, instance=self.object)
        return super().dispatch(request, *args, **kwargs)

    def get_page_title(self) -> str:
        return self.object.key

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        if self.form.is_valid():
            self.form.save()
            messages.success(request, _("Saved."))
            return redirect("open_ams_reports:publication", self.object.pk)
        return self.get(request, *args, **kwargs)

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        pub = self.object
        base = reverse("api-v1:report_latest", kwargs={"key": pub.key, "fmt": "json"})
        secret_url = (
            reverse("api-v1:report_secret", kwargs={"key": pub.key, "secret": pub.secret, "fmt": "json"})
            if pub.secret
            else ""
        )
        context.update(
            item=pub,
            form=self.form,
            latest_url=base,
            secret_url=secret_url,
            personal=publishing.personal_paths(pub),
            runs=pub.runs.all()[:20],
            webhooks=pub.webhooks.all(),
            deliveries=WebhookDelivery.objects.filter(target__publication=pub).select_related("target", "run")[:20],
            clients=pub.clients.order_by("name"),
            is_publisher=pub.publisher_id == self.request.user.pk,
        )
        return context


def _back(pub: Publication) -> HttpResponse:
    return redirect("open_ams_reports:publication", pub.pk)


@require_POST
def secret(request: HttpRequest, pk: int) -> HttpResponse:
    _require(request)
    pub = _publication(pk)
    if request.POST.get("clear"):
        publishing.clear_secret(pub)
        messages.success(request, _("The secret URL no longer works."))
        return _back(pub)
    try:
        publishing.set_secret(pub)
    except ValidationError as error:
        messages.error(request, error.messages[0])
    else:
        messages.success(request, _("A new secret URL is ready; the old one no longer works."))
    return _back(pub)


@require_POST
def take_over(request: HttpRequest, pk: int) -> HttpResponse:
    _require(request)
    pub = _publication(pk)
    try:
        publishing.take_over(request.user, pub)
    except ValidationError as error:
        messages.error(request, error.messages[0])
    else:
        messages.success(request, _("You are now its publisher; it runs with your permissions."))
    return _back(pub)


@require_POST
def unpublish(request: HttpRequest, pk: int) -> HttpResponse:
    _require(request)
    pub = _publication(pk)
    for run in pub.runs.exclude(result=""):
        run.result.delete(save=False)
    pub.delete()
    messages.success(request, _("Unpublished; its URLs no longer work."))
    return redirect("open_ams_reports:published")


@require_POST
def add_webhook(request: HttpRequest, pk: int) -> HttpResponse:
    _require(request)
    pub = _publication(pk)
    try:
        webhooks.add_target(pub, request.POST.get("url", "").strip(), send_body=bool(request.POST.get("send_body")))
    except ValidationError as error:
        messages.error(request, " ".join(error.messages))
    else:
        messages.success(request, _("Webhook added. Its signing secret is shown on this page."))
    return _back(pub)


@require_POST
def remove_webhook(request: HttpRequest, pk: int, target: int) -> HttpResponse:
    _require(request)
    pub = _publication(pk)
    pub.webhooks.filter(pk=target).delete()
    messages.success(request, _("Webhook removed."))
    return _back(pub)


@require_POST
def retry_delivery(request: HttpRequest, pk: int, delivery: int) -> HttpResponse:
    _require(request)
    pub = _publication(pk)
    found = WebhookDelivery.objects.filter(pk=delivery, target__publication=pub, state=DeliveryState.FAILED).first()
    if found is None:
        raise Http404
    webhooks.retry(found)
    messages.success(request, _("The push will be tried again."))
    return _back(pub)
