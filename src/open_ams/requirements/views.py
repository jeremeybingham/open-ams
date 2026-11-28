# SPDX-License-Identifier: AGPL-3.0-or-later
"""Staff screens for credentials (D-0042, D-0138, D-0165): add one to a person, change or remove one, and check one
with an outside issuer through a layer's adapter. Staff screens for evidence (D-0040, D-0166): add it, change or
remove it, approve or reject a member's submission, download its file. Staff screens for requirement exemptions
(D-0039, D-0167): grant one to a person, change or remove it; who granted it is recorded.

Every check goes through the permission service: actions with ``can``, people and credentials through ``scoped``,
form fields through ``can_edit`` on the ``credentials`` catalogue source.
"""

from typing import Any, ClassVar

from django import forms
from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import redirect
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from django.views.generic import TemplateView
from wagtail.admin.views.generic.base import WagtailAdminTemplateMixin

from open_ams.people.models import Organization, Person
from open_ams.permissions import Subject, can, can_edit, can_see, scoped, staff
from open_ams.requirements import credentials, evidence
from open_ams.requirements.models import (
    Credential,
    CredentialSource,
    CredentialType,
    Evidence,
    EvidenceKind,
    EvidenceSource,
    EvidenceStatus,
    RequirementExemption,
    RequirementRule,
)

ADD, CHANGE, DELETE = "requirements.add_credential", "requirements.change_credential", "requirements.delete_credential"
DATE = forms.DateInput(attrs={"type": "date"})
FORM_FIELDS = (
    "type", "number", "region", "issuer", "issuer_name", "issued_on", "expires_on", "status", "checked_against",
)  # fmt: skip


def _require(request: HttpRequest, *permissions: str) -> Subject:
    subject = staff(request.user)
    if not all(can(subject, p) for p in permissions):
        raise PermissionDenied
    return subject


class CredentialForm(forms.ModelForm):
    checked_now = forms.BooleanField(
        label=_("Checked today"),
        required=False,
        help_text=_("Tick when you have just confirmed it with the issuer; say how under “checked against”."),
    )

    class Meta:
        model = Credential
        fields = FORM_FIELDS
        widgets: ClassVar = {"issued_on": DATE, "expires_on": DATE}

    def __init__(self, *args: Any, subject: Subject, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        types = CredentialType.objects.filter(active=True)
        if self.instance.type_id:
            types = CredentialType.objects.filter(pk=self.instance.type_id) | types
        self.fields["type"].queryset = types
        # Issuers are bodies other than offices and firms: licensing boards, institutes, associations.
        self.fields["issuer"].queryset = Organization.objects.filter(
            kind__in=(Organization.Kind.OTHER, Organization.Kind.ASSOCIATION)
        ).order_by("name")
        for name in FORM_FIELDS:
            if not can_edit(subject, "credentials", name):
                del self.fields[name]
        if "checked_against" not in self.fields:
            del self.fields["checked_now"]

    def clean(self) -> dict[str, Any]:
        data = super().clean()
        if data.get("checked_now") and not data.get("checked_against"):
            self.add_error("checked_against", _("Say what you checked it against."))
        return data


class _StaffView(WagtailAdminTemplateMixin, TemplateView):
    header_icon = "doc-full"
    template_name = "requirements/staff/credential_form.html"

    def get_breadcrumbs_items(self) -> list[dict[str, Any]]:
        name = self.person.display_name if can_see(self.subject, "people", "name") else _("Person")
        return [
            {"url": reverse("wagtailadmin_home"), "label": _("Home")},
            {"url": self.back, "label": name},
            {"url": "", "label": self.get_page_title()},
        ]

    @property
    def back(self) -> str:
        return reverse("open_ams_people:member", args=[self.person.pk])

    def save(self, request: HttpRequest, form: CredentialForm) -> HttpResponse | None:
        credential = form.save(commit=False)
        if form.cleaned_data.get("checked_now"):
            credential.checked_at = timezone.now()
            credential.check_note = ""
        try:
            credential.full_clean()
        except ValidationError as error:
            form.add_error(None, error)
            return None
        credential.save()
        return redirect(self.back)

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context.update(person=self.person, form=self.form, back=self.back)
        return context


class CredentialAddView(_StaffView):
    page_title = _("Add a credential")

    def setup_person(self, request: HttpRequest, person_pk: int) -> None:
        self.subject = _require(request, ADD)
        self.person = scoped(self.subject, "people", Person.objects.all()).filter(pk=person_pk).first()
        if self.person is None:
            raise Http404

    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        self.setup_person(request, kwargs["person_pk"])
        self.form = CredentialForm(subject=self.subject, instance=Credential(person=self.person))
        return super().get(request, *args, **kwargs)

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        self.setup_person(request, kwargs["person_pk"])
        instance = Credential(person=self.person, source=CredentialSource.STAFF)
        self.form = CredentialForm(request.POST, subject=self.subject, instance=instance)
        if self.form.is_valid() and (done := self.save(request, self.form)):
            messages.success(request, _("The credential was added."))
            return done
        return self.render_to_response(self.get_context_data(**kwargs))


class CredentialEditView(_StaffView):
    page_title = _("Credential")

    def setup_credential(self, request: HttpRequest, pk: int) -> None:
        self.subject = _require(request, CHANGE)
        rows = scoped(self.subject, "credentials", Credential.objects.select_related("person", "type"))
        self.credential = rows.filter(pk=pk).first()
        if self.credential is None:
            raise Http404
        self.person = self.credential.person

    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        self.setup_credential(request, kwargs["pk"])
        self.form = CredentialForm(subject=self.subject, instance=self.credential)
        return super().get(request, *args, **kwargs)

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        self.setup_credential(request, kwargs["pk"])
        here = reverse("open_ams_requirements:credential", args=[self.credential.pk])
        if request.POST.get("delete"):
            _require(request, DELETE)
            self.credential.delete()
            messages.success(request, _("The credential was removed."))
            return redirect(self.back)
        if adapter_key := request.POST.get("check"):
            try:
                result = credentials.check(self.credential, adapter_key, by=self.subject)
            except ValidationError as error:
                messages.error(request, " ".join(error.messages))
            except Exception:  # the issuer could not be reached; the log has the error, the screen a short line
                credentials.logger.exception(
                    "credential check failed",
                    extra={"fields": {"credential_id": self.credential.pk, "adapter": adapter_key}},
                )
                messages.error(request, _("The check could not be made. Try again later."))
            else:
                if result.found:
                    messages.success(request, _("The issuer has this credential; it was updated."))
                else:
                    messages.warning(request, _("The issuer does not have this credential; nothing was changed."))
            return redirect(here)
        self.form = CredentialForm(request.POST, subject=self.subject, instance=self.credential)
        if self.form.is_valid() and (done := self.save(request, self.form)):
            messages.success(request, _("The credential was saved."))
            return done
        return self.render_to_response(self.get_context_data(**kwargs))

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context.update(
            credential=self.credential,
            adapters=credentials.adapters_for(self.credential),
            can_delete=can(self.subject, DELETE),
        )
        return context


# --- evidence (D-0040, D-0166) ---

ADD_EVIDENCE, CHANGE_EVIDENCE = "requirements.add_evidence", "requirements.change_evidence"
DELETE_EVIDENCE, DECIDE_EVIDENCE = "requirements.delete_evidence", "requirements.decide_evidence"
EVIDENCE_FIELDS = ("kind", "title", "provider", "hours", "completed_on")


class EvidenceForm(forms.ModelForm):
    """Staff entry of evidence. The file is checked by ``evidence.check_file``; it may be edited only by those who
    may edit ``file_name``."""

    upload = forms.FileField(label=_("File"), required=False, help_text=_("A PDF, JPEG or PNG file."))
    remove_file = forms.BooleanField(label=_("Remove the file"), required=False)

    class Meta:
        model = Evidence
        fields = EVIDENCE_FIELDS
        widgets: ClassVar = {"completed_on": DATE}

    def __init__(self, *args: Any, subject: Subject, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        kinds = EvidenceKind.objects.filter(active=True)
        if self.instance.kind_id:
            kinds = EvidenceKind.objects.filter(pk=self.instance.kind_id) | kinds
        self.fields["kind"].queryset = kinds
        for name in EVIDENCE_FIELDS:
            if not can_edit(subject, "evidence", name):
                del self.fields[name]
        if not can_edit(subject, "evidence", "file_name"):
            del self.fields["upload"]
        if "upload" not in self.fields or not self.instance.file:
            del self.fields["remove_file"]

    def clean_upload(self) -> Any:
        upload = self.cleaned_data.get("upload")
        if upload:
            evidence.check_file(upload)
        return upload


def _scoped_evidence(subject: Subject, pk: int) -> Evidence:
    found = scoped(subject, "evidence", Evidence.objects.select_related("person", "kind")).filter(pk=pk).first()
    if found is None:
        raise Http404
    return found


class _EvidenceView(_StaffView):
    template_name = "requirements/staff/evidence_form.html"

    def save_form(self, form: EvidenceForm) -> bool:
        record = form.save(commit=False)
        try:
            with transaction.atomic():
                if form.cleaned_data.get("upload"):
                    evidence.replace_file(record, form.cleaned_data["upload"])
                elif form.cleaned_data.get("remove_file"):
                    evidence.replace_file(record, None)
                record.full_clean()
                record.save()
        except ValidationError as error:
            form.add_error(None, error)
            return False
        return True


class EvidenceAddView(_EvidenceView):
    page_title = _("Add evidence")

    def setup_person(self, request: HttpRequest, person_pk: int) -> None:
        self.subject = _require(request, ADD_EVIDENCE)
        self.person = scoped(self.subject, "people", Person.objects.all()).filter(pk=person_pk).first()
        if self.person is None:
            raise Http404

    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        self.setup_person(request, kwargs["person_pk"])
        self.form = EvidenceForm(subject=self.subject, instance=Evidence(person=self.person))
        return super().get(request, *args, **kwargs)

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        self.setup_person(request, kwargs["person_pk"])
        instance = Evidence(person=self.person, source=EvidenceSource.STAFF, entered_by=request.user)
        self.form = EvidenceForm(request.POST, request.FILES, subject=self.subject, instance=instance)
        if self.form.is_valid() and self.save_form(self.form):
            messages.success(request, _("The evidence was added."))
            return redirect(self.back)
        return self.render_to_response(self.get_context_data(**kwargs))


class EvidenceEditView(_EvidenceView):
    page_title = _("Evidence")

    def setup_evidence(self, request: HttpRequest, pk: int) -> None:
        self.subject = staff(request.user)
        if not (can(self.subject, CHANGE_EVIDENCE) or can(self.subject, DECIDE_EVIDENCE)):
            raise PermissionDenied
        self.evidence = _scoped_evidence(self.subject, pk)
        self.person = self.evidence.person

    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        self.setup_evidence(request, kwargs["pk"])
        self.form = self._form()
        return super().get(request, *args, **kwargs)

    def _form(self, *args: Any) -> EvidenceForm | None:
        if not can(self.subject, CHANGE_EVIDENCE):
            return None
        return EvidenceForm(*args, subject=self.subject, instance=self.evidence)

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        self.setup_evidence(request, kwargs["pk"])
        here = reverse("open_ams_requirements:evidence", args=[self.evidence.pk])
        if request.POST.get("delete"):
            _require(request, DELETE_EVIDENCE)
            self.evidence.delete()
            messages.success(request, _("The evidence was removed."))
            return redirect(self.back)
        if decision := request.POST.get("decide"):
            _require(request, DECIDE_EVIDENCE)
            decide = {"approve": evidence.approve, "reject": evidence.reject}.get(decision)
            if decide is None:
                raise Http404
            try:
                decide(self.evidence, by=request.user, note=request.POST.get("note", "").strip())
            except ValidationError as error:
                messages.error(request, " ".join(error.messages))
            else:
                done = _("The evidence was approved.") if decision == "approve" else _("The evidence was not approved.")
                messages.success(request, done)
            return redirect(here)
        self.form = self._form(request.POST, request.FILES)
        if self.form is None:
            raise PermissionDenied
        if self.form.is_valid() and self.save_form(self.form):
            messages.success(request, _("The evidence was saved."))
            return redirect(self.back)
        return self.render_to_response(self.get_context_data(**kwargs))

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context.update(
            evidence=self.evidence,
            pending=self.evidence.status == EvidenceStatus.PENDING,
            can_decide=can(self.subject, DECIDE_EVIDENCE),
            can_delete=can(self.subject, DELETE_EVIDENCE),
            show_file=bool(self.evidence.file) and can_see(self.subject, "evidence", "file_name"),
        )
        return context


def evidence_file(request: HttpRequest, pk: int) -> HttpResponse:
    """A staff member downloads the file of evidence they may see."""
    subject = _require(request, "requirements.view_evidence")
    found = _scoped_evidence(subject, pk)
    if not found.file or not can_see(subject, "evidence", "file_name"):
        raise Http404
    return evidence.file_response(found)


# --- requirement exemptions (D-0039, D-0167) ---

ADD_EXEMPTION, CHANGE_EXEMPTION = "requirements.add_requirementexemption", "requirements.change_requirementexemption"
DELETE_EXEMPTION = "requirements.delete_requirementexemption"


class ExemptionForm(forms.ModelForm):
    class Meta:
        model = RequirementExemption
        fields = ("rule", "reason", "starts_on", "ends_on")
        widgets: ClassVar = {"starts_on": DATE, "ends_on": DATE}

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        rules = RequirementRule.objects.filter(active=True)
        if self.instance.rule_id:
            rules = RequirementRule.objects.filter(pk=self.instance.rule_id) | rules
        self.fields["rule"].queryset = rules.order_by("order", "label")


class _ExemptionView(_StaffView):
    template_name = "requirements/staff/exemption_form.html"
    exemption: RequirementExemption | None = None

    def save_form(self, form: ExemptionForm) -> bool:
        exemption = form.save(commit=False)
        try:
            exemption.full_clean()
        except ValidationError as error:
            form.add_error(None, error)
            return False
        exemption.save()
        return True

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context.update(exemption=self.exemption, can_delete=can(self.subject, DELETE_EXEMPTION))
        return context


class ExemptionAddView(_ExemptionView):
    page_title = _("Add an exemption")

    def setup_person(self, request: HttpRequest, person_pk: int) -> None:
        self.subject = _require(request, ADD_EXEMPTION)
        self.person = scoped(self.subject, "people", Person.objects.all()).filter(pk=person_pk).first()
        if self.person is None:
            raise Http404

    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        self.setup_person(request, kwargs["person_pk"])
        self.form = ExemptionForm(instance=RequirementExemption(person=self.person))
        return super().get(request, *args, **kwargs)

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        self.setup_person(request, kwargs["person_pk"])
        instance = RequirementExemption(person=self.person, granted_by=request.user)
        self.form = ExemptionForm(request.POST, instance=instance)
        if self.form.is_valid() and self.save_form(self.form):
            messages.success(request, _("The exemption was added."))
            return redirect(self.back)
        return self.render_to_response(self.get_context_data(**kwargs))


class ExemptionEditView(_ExemptionView):
    page_title = _("Exemption")

    def setup_exemption(self, request: HttpRequest, pk: int) -> None:
        self.subject = _require(request, CHANGE_EXEMPTION)
        rows = scoped(self.subject, "requirement_exemptions", RequirementExemption.objects.select_related("person"))
        self.exemption = rows.filter(pk=pk).first()
        if self.exemption is None:
            raise Http404
        self.person = self.exemption.person

    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        self.setup_exemption(request, kwargs["pk"])
        self.form = ExemptionForm(instance=self.exemption)
        return super().get(request, *args, **kwargs)

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        self.setup_exemption(request, kwargs["pk"])
        if request.POST.get("delete"):
            _require(request, DELETE_EXEMPTION)
            self.exemption.delete()
            messages.success(request, _("The exemption was removed."))
            return redirect(self.back)
        self.form = ExemptionForm(request.POST, instance=self.exemption)
        if self.form.is_valid() and self.save_form(self.form):
            messages.success(request, _("The exemption was saved."))
            return redirect(self.back)
        return self.render_to_response(self.get_context_data(**kwargs))
