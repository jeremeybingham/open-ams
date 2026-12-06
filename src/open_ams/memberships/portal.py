# SPDX-License-Identifier: AGPL-3.0-or-later
"""Applying for a membership in the member portal (D-0038, D-0142).

``apply_list`` shows the person's applications (what stands, which steps are open) and the types they may apply for;
``apply`` is the form for one type: the person's details they may edit (the profile's form), the membership's custom
fields they may edit and the type's questions. Everything reads and writes through the permission service with the
``member(user)`` subject; the application is made by ``applications.submit``.
"""

import datetime
from typing import Any

from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.utils.translation import gettext as _

from open_ams.core.custom import custom_field_access, definitions_for
from open_ams.memberships import applications
from open_ams.memberships.models import (
    Application,
    ApplicationDraft,
    ApplicationQuestion,
    Membership,
    MembershipType,
    status_labels,
)
from open_ams.people import edit
from open_ams.people import forms as people_forms
from open_ams.people.models import Person
from open_ams.permissions import Access, Subject, can_see, member, scoped
from open_ams.portal.shortcuts import no_record

PREFIX = "application"


def _own(request: HttpRequest) -> tuple[Subject, Person | None]:
    subject = member(request.user)
    return subject, scoped(subject, "people", Person.objects.all()).first()


def _question_field(question: ApplicationQuestion) -> forms.Field:
    common = {"label": question.label, "required": question.required, "help_text": question.help_text}
    kind = ApplicationQuestion.Kind
    match question.kind:
        case kind.LONG_TEXT:
            return forms.CharField(**common, widget=forms.Textarea(attrs={"rows": 4}))
        case kind.YES_NO:
            return forms.TypedChoiceField(
                **common,
                choices=[("", _("Choose")), ("yes", _("Yes")), ("no", _("No"))],
                coerce=lambda value: value == "yes",
                empty_value=None,
            )
        case kind.CHOICE:
            return forms.ChoiceField(**common, choices=[("", _("Choose")), *((c, c) for c in question.choices)])
    return forms.CharField(**common, max_length=1000)


class ApplicationForm(forms.Form):
    """The membership's custom fields the member may edit (``custom__<key>``), then the type's questions
    (``answer__<key>``)."""

    def __init__(self, *args: Any, membership_type: MembershipType, subject: Subject, **kwargs: Any) -> None:
        super().__init__(*args, prefix=PREFIX, **kwargs)
        self.custom_keys: list[str] = []
        for definition in definitions_for(Membership):
            if definition.active and custom_field_access(subject, definition) >= Access.EDIT:
                self.fields[f"custom__{definition.key}"] = people_forms.custom_form_field(definition)
                self.custom_keys.append(definition.key)
        self.question_keys: list[str] = []
        for question in membership_type.application_questions.all():
            self.fields[f"answer__{question.key}"] = _question_field(question)
            self.question_keys.append(question.key)

    def values(self, part: str, keys: list[str]) -> dict[str, Any]:
        found = {}
        for key in keys:
            value = self.cleaned_data.get(f"{part}__{key}")
            if value not in (None, ""):
                found[key] = value.isoformat() if isinstance(value, datetime.date) else value
        return found


def _draft_initial(draft: ApplicationDraft | None) -> dict[str, Any]:
    """What staff filled in when they started the application, as the form's starting values."""
    if draft is None:
        return {}
    initial: dict[str, Any] = {f"custom__{key}": value for key, value in draft.custom.items()}
    for key, value in draft.answers.items():
        initial[f"answer__{key}"] = ("yes" if value else "no") if isinstance(value, bool) else value
    return initial


@login_required
def apply_list(request: HttpRequest) -> HttpResponse:
    subject, person = _own(request)
    if person is None:
        return no_record(request)
    labels = status_labels()
    sees_steps = can_see(subject, "membership_application_steps", "step")
    rows = []
    mine = scoped(subject, "membership_applications", Application.objects.select_related("type", "membership"))
    for application in mine.order_by("-submitted_at", "-pk"):
        steps = scoped(subject, "membership_application_steps", application.steps.select_related("step"))
        rows.append(
            {
                "application": application,
                "status": labels[application.membership.status]
                if can_see(subject, "membership_applications", "status")
                else "",
                "steps": list(steps) if sees_steps else [],
            }
        )
    open_types = [t for t in applications.open_types() if applications.blocked(person, t) is None]
    started = {d.type_id for d in ApplicationDraft.objects.filter(person=person)}
    context = {
        "page_title": _("Apply for membership"),
        "rows": rows,
        "types": open_types,
        "started": [t for t in open_types if t.pk in started],
    }
    return render(request, "memberships/portal/apply_list.html", context)


@login_required
def apply(request: HttpRequest, code: str) -> HttpResponse:
    subject, person = _own(request)
    if person is None:
        return no_record(request)
    membership_type = applications.open_types().filter(code=code).first()
    if membership_type is None:
        raise Http404
    if reason := applications.blocked(person, membership_type):
        messages.error(request, reason)
        return redirect("memberships_portal:apply_list")
    data = request.POST if request.method == "POST" else None
    details = people_forms.details_form(subject, person, data)
    draft = ApplicationDraft.objects.filter(person=person, type=membership_type).first()
    form = ApplicationForm(data, membership_type=membership_type, subject=subject, initial=_draft_initial(draft))
    if data is not None and form.is_valid() and (details is None or details.is_valid()):
        try:
            with transaction.atomic():
                if details is not None:
                    edit.update_person(person, by=subject, values=details.values(), custom=details.custom_values())
                applications.submit(
                    person,
                    membership_type,
                    answers=form.values("answer", form.question_keys),
                    custom=form.values("custom", form.custom_keys),
                )
        except ValidationError as error:
            _errors_to_form(form, error)
        else:
            messages.success(request, _("Thank you: your application was sent."))
            return redirect("memberships_portal:apply_list")
    context = {
        "page_title": _("Apply: %(type)s") % {"type": membership_type.label},
        "membership_type": membership_type,
        "details": details,
        "form": form,
        "started_by_staff": draft is not None,
    }
    return render(request, "memberships/portal/apply.html", context)


def _errors_to_form(form: ApplicationForm, error: ValidationError) -> None:
    if not hasattr(error, "error_dict"):
        form.add_error(None, error)
        return
    for field, part in (("answers", "answer"), ("custom", "custom")):
        for message in error.message_dict.pop(field, []):
            key, _sep, text = message.partition(": ")
            name = f"{part}__{key}"
            form.add_error(name if name in form.fields else None, text or message)
    for messages_ in error.message_dict.values():
        form.add_error(None, messages_)
