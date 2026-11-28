# SPDX-License-Identifier: AGPL-3.0-or-later
"""Staff screens for letters and certificates (D-0138, D-0169): issue one from the member page, open one (download
it, withdraw it), and request, follow and download batches. Every check goes through the permission service."""

from typing import Any

from django import forms
from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db import transaction
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from django.views.decorators.http import require_POST
from django.views.generic import TemplateView
from wagtail.admin.views.generic.base import WagtailAdminTemplateMixin

from open_ams.documents import registry, service, tasks
from open_ams.documents.models import Document, DocumentBatch
from open_ams.memberships.models import MembershipType
from open_ams.people.models import Person
from open_ams.permissions import Subject, can, can_see, scoped, staff

VIEW, ADD, WITHDRAW = "documents.view_document", "documents.add_document", "documents.withdraw_document"
VIEW_BATCH, ADD_BATCH = "documents.view_documentbatch", "documents.add_documentbatch"


def _require(request: HttpRequest, *permissions: str) -> Subject:
    subject = staff(request.user)
    if not all(can(subject, p) for p in permissions):
        raise PermissionDenied
    return subject


def _person(subject: Subject, pk: int) -> Person:
    person = scoped(subject, "people", Person.objects.all()).filter(pk=pk).first()
    if person is None:
        raise Http404
    return person


def _document(subject: Subject, pk: int) -> Document:
    found = scoped(subject, "documents", Document.objects.select_related("person")).filter(pk=pk).first()
    if found is None:
        raise Http404
    return found


@require_POST
def issue(request: HttpRequest, person_pk: int) -> HttpResponse:
    subject = _require(request, VIEW, ADD)
    person = _person(subject, person_pk)
    try:
        document = service.issue(
            request.POST.get("kind", ""), person, request.POST.get("offer", ""), by=request.user,
            base_url=request.build_absolute_uri("/"),
        )  # fmt: skip
    except ValidationError as error:
        messages.error(request, " ".join(error.messages))
        return redirect("open_ams_people:member", person.pk)
    return redirect("open_ams_documents:document", document.pk)


def document_file(request: HttpRequest, pk: int) -> HttpResponse:
    document = _document(_require(request, VIEW), pk)
    return service.pdf_response(document.file, service.file_name(document))


class _StaffView(WagtailAdminTemplateMixin, TemplateView):
    header_icon = "doc-full"

    def get_breadcrumbs_items(self) -> list[dict[str, Any]]:
        return [
            {"url": reverse("wagtailadmin_home"), "label": _("Home")},
            *self.trail(),
            {"url": "", "label": self.get_page_title()},
        ]

    def trail(self) -> list[dict[str, Any]]:
        return []


class WithdrawForm(forms.Form):
    reason = forms.CharField(label=_("Why it is withdrawn"), max_length=300)


class DocumentView(_StaffView):
    template_name = "documents/staff/document.html"

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        self.subject = _require(request, VIEW)
        self.document = _document(self.subject, kwargs["pk"])
        self.can_withdraw = can(self.subject, WITHDRAW) and self.document.valid
        self.form = WithdrawForm(request.POST or None)
        return super().dispatch(request, *args, **kwargs)

    def get_page_title(self) -> str:
        return self.document.title

    def trail(self) -> list[dict[str, Any]]:
        person = self.document.person
        name = person.display_name if can_see(self.subject, "people", "name") else _("Person")
        return [{"url": reverse("open_ams_people:member", args=[person.pk]), "label": name}]

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        if not self.can_withdraw:
            raise PermissionDenied
        if self.form.is_valid():
            service.withdraw(self.document, self.form.cleaned_data["reason"], by=request.user)
            messages.success(request, _("The document is withdrawn: the check page now says it is not valid."))
            return redirect("open_ams_documents:document", self.document.pk)
        return self.render_to_response(self.get_context_data(**kwargs))

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context.update(document=self.document, form=self.form, can_withdraw=self.can_withdraw)
        return context


class BatchListView(_StaffView):
    template_name = "documents/staff/batch_list.html"
    page_title = _("Document batches")

    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        self.subject = _require(request, VIEW_BATCH)
        return super().get(request, *args, **kwargs)

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        page = Paginator(DocumentBatch.objects.order_by("-created_at", "-pk"), 50).get_page(self.request.GET.get("p"))
        context.update(page=page, can_add=can(self.subject, ADD_BATCH) and can(self.subject, ADD))
        return context


class BatchForm(forms.Form):
    kind = forms.ChoiceField(label=_("Document"))
    title = forms.CharField(label=_("Title"), max_length=200, help_text=_("For you to find the batch again."))
    types = forms.ModelMultipleChoiceField(
        label=_("Membership types"), queryset=MembershipType.objects.all(), widget=forms.CheckboxSelectMultiple,
        help_text=_("Active members of these types, with this association, get the document."),
    )  # fmt: skip

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.fields["kind"].choices = registry.kind_choices()


class BatchCreateView(_StaffView):
    template_name = "documents/staff/batch_new.html"
    page_title = _("Request a document batch")

    def trail(self) -> list[dict[str, Any]]:
        return [{"url": reverse("open_ams_documents:batches"), "label": _("Document batches")}]

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        self.subject = _require(request, VIEW_BATCH, ADD_BATCH, ADD)
        self.form = BatchForm(request.POST or None)
        return super().dispatch(request, *args, **kwargs)

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        if self.form.is_valid():
            data = self.form.cleaned_data
            with transaction.atomic():
                batch = DocumentBatch.objects.create(kind=data["kind"], title=data["title"], created_by=request.user)
                batch.membership_types.set(data["types"])
                transaction.on_commit(lambda: tasks.run_batch.defer(batch_id=batch.pk))
            return redirect("open_ams_documents:batch", batch.pk)
        return self.render_to_response(self.get_context_data(**kwargs))

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context["form"] = self.form
        return context


class BatchView(_StaffView):
    template_name = "documents/staff/batch.html"

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        self.subject = _require(request, VIEW_BATCH)
        self.batch = DocumentBatch.objects.filter(pk=kwargs["pk"]).first()
        if self.batch is None:
            raise Http404
        return super().dispatch(request, *args, **kwargs)

    def get_page_title(self) -> str:
        return self.batch.title

    def trail(self) -> list[dict[str, Any]]:
        return [{"url": reverse("open_ams_documents:batches"), "label": _("Document batches")}]

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        kind = registry.get_kind(self.batch.kind)
        context.update(
            batch=self.batch,
            kind_label=kind.label if kind else self.batch.kind,
            types=list(self.batch.membership_types.all()),
            can_download=can(self.subject, VIEW),
        )
        return context


def batch_file(request: HttpRequest, pk: int) -> HttpResponse:
    _require(request, VIEW_BATCH, VIEW)
    batch = DocumentBatch.objects.filter(pk=pk).first()
    if batch is None or not batch.file:
        raise Http404
    return service.pdf_response(batch.file, f"batch-{batch.pk}.pdf")
