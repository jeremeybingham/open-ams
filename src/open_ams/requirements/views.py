# SPDX-License-Identifier: AGPL-3.0-or-later
"""Staff screens for credentials (D-0042, D-0138, D-0165): add one to a person, change or remove one, and check one
with an outside issuer through a layer's adapter.

Every check goes through the permission service: actions with ``can``, people and credentials through ``scoped``,
form fields through ``can_edit`` on the ``credentials`` catalogue source.
"""

from typing import Any, ClassVar

from django import forms
from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import redirect
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from django.views.generic import TemplateView
from wagtail.admin.views.generic.base import WagtailAdminTemplateMixin

from open_ams.people.models import Organization, Person
from open_ams.permissions import Subject, can, can_edit, can_see, scoped, staff
from open_ams.requirements import credentials
from open_ams.requirements.models import Credential, CredentialSource, CredentialType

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
