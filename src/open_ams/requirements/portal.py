# SPDX-License-Identifier: AGPL-3.0-or-later
"""Evidence and requirements in the member portal (D-0040, D-0142, D-0166, D-0167).

``evidence_list`` shows the member's own evidence (what counts, what waits for approval) with their approved hours;
``evidence_submit`` is the form for evidence of an outside course, with its file; ``evidence_file`` downloads the
file of one of their own records. ``requirement_list`` shows the member's requirement statuses: the current cycle
of each rule and any earlier one still overdue, with the deadline and progress. Everything reads through the
permission service with the ``member(user)`` subject; the form offers only the fields the member may edit, and the
record is made by ``evidence.submit``.
"""

from typing import Any, ClassVar

from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db.models import Sum
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from open_ams.people.models import Person
from open_ams.permissions import Subject, can_edit, can_see, member, scoped
from open_ams.requirements import engine, evidence
from open_ams.requirements.models import Evidence, EvidenceKind, EvidenceStatus, RequirementStatus

FIELDS = ("kind", "title", "provider", "hours", "completed_on")


class SubmitForm(forms.ModelForm):
    upload = forms.FileField(
        label=gettext_lazy("Certificate or record of the course"),
        help_text=gettext_lazy("A PDF, JPEG or PNG file."),
    )

    class Meta:
        model = Evidence
        fields = FIELDS
        widgets: ClassVar = {"completed_on": forms.DateInput(attrs={"type": "date"})}

    def __init__(self, *args: Any, subject: Subject, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.fields["kind"].queryset = EvidenceKind.objects.filter(active=True)
        self.fields["hours"].min_value = 0
        self.allowed = all(can_edit(subject, "evidence", f) for f in (*FIELDS, "file_name"))

    def clean_upload(self) -> Any:
        upload = self.cleaned_data.get("upload")
        if upload:
            evidence.check_file(upload)
        return upload


def _own(request: HttpRequest) -> tuple[Subject, Person | None]:
    subject = member(request.user)
    return subject, scoped(subject, "people", Person.objects.all()).first()


def _no_record(request: HttpRequest) -> HttpResponse:
    return render(request, "portal/no_record.html", {"page_title": _("No member record")})


@login_required
def evidence_list(request: HttpRequest) -> HttpResponse:
    subject, person = _own(request)
    if person is None:
        return _no_record(request)
    visible = all(can_see(subject, "evidence", f) for f in ("kind", "title", "hours", "completed_on", "status"))
    rows = scoped(subject, "evidence", Evidence.objects.select_related("kind")) if visible else Evidence.objects.none()
    rows = rows.order_by("-completed_on", "-pk")
    approved = rows.filter(status=EvidenceStatus.APPROVED).aggregate(total=Sum("hours"))["total"] or 0
    context = {
        "page_title": _("My learning"),
        "rows": list(rows),
        "approved_hours": approved,
        "show_file": can_see(subject, "evidence", "file_name"),
        "can_submit": SubmitForm(subject=subject).allowed,
    }
    return render(request, "requirements/portal/evidence_list.html", context)


@login_required
def evidence_submit(request: HttpRequest) -> HttpResponse:
    subject, person = _own(request)
    if person is None:
        return _no_record(request)
    data = (request.POST, request.FILES) if request.method == "POST" else ()
    form = SubmitForm(*data, subject=subject)
    if not form.allowed:
        raise Http404
    if data and form.is_valid():
        values = {f: form.cleaned_data[f] for f in FIELDS}
        try:
            evidence.submit(person, **values, file=form.cleaned_data["upload"], by=request.user)
        except ValidationError as error:
            form.add_error(None, error)
        else:
            messages.success(request, _("Thank you: your evidence was sent. It counts once staff approve it."))
            return redirect("requirements_portal:evidence_list")
    context = {"page_title": _("Send evidence of a course"), "form": form}
    return render(request, "requirements/portal/evidence_submit.html", context)


@login_required
def evidence_file(request: HttpRequest, uuid: str) -> HttpResponse:
    subject, person = _own(request)
    if person is None or not can_see(subject, "evidence", "file_name"):
        raise Http404
    found = scoped(subject, "evidence", Evidence.objects.all()).filter(uuid=uuid).first()
    if found is None or not found.file:
        raise Http404
    return evidence.file_response(found)


@login_required
def requirement_list(request: HttpRequest) -> HttpResponse:
    subject, person = _own(request)
    if person is None:
        return _no_record(request)
    visible = all(can_see(subject, "requirement_statuses", f) for f in ("rule", "deadline", "state"))
    rows = scoped(subject, "requirement_statuses", RequirementStatus.objects.all()) if visible else None
    context = {
        "page_title": _("My requirements"),
        "rows": engine.current_rows(rows) if rows is not None else [],
        "show_progress": can_see(subject, "requirement_statuses", "progress"),
    }
    return render(request, "requirements/portal/requirement_list.html", context)
