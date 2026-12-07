# SPDX-License-Identifier: AGPL-3.0-or-later
"""Staff screens that add memberships and terms by hand and correct a term's dates (#182).

They save through ``open_ams.memberships.edit``, which checks the action permissions, the record scopes and the field
policy again. A failed eligibility check comes back as warnings above the form: staff go ahead by giving a note,
which is kept on the term (D-0200). Saving a term that is over, grace included, on a provisional or active membership
asks for a confirmation that says what the daily job will do (D-0208).
"""

import datetime
from typing import Any, ClassVar

from django import forms
from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.formats import date_format
from django.utils.translation import gettext_lazy as _

from open_ams.accounts import invitations
from open_ams.memberships import applications, edit
from open_ams.memberships.models import (
    Membership,
    MembershipTerm,
    MembershipType,
    Status,
    StatusChange,
    status_labels,
)
from open_ams.memberships.portal import ApplicationForm, _errors_to_form
from open_ams.memberships.terms import next_term_dates, term_end
from open_ams.memberships.views import DATE
from open_ams.people.models import Organization, Person
from open_ams.people.staff_edit import _FormView, find, record_url, require
from open_ams.permissions import Subject, can, scoped

NOTE_HELP = _("Why the membership or term is entered by hand. Needed to go ahead when an eligibility check fails.")
NOTE_BOX = forms.Textarea(attrs={"rows": 3})
END_HELP = _("Leave empty for the end the membership type's term rule gives.")


def _membership(subject: Subject, pk: int) -> Membership:
    row = scoped(subject, "memberships", Membership.objects.select_related("type", "person", "organization"))
    found = row.filter(pk=pk).first()
    if found is None:
        raise Http404
    return found


def _show_errors(form: forms.Form, error: ValidationError) -> None:
    if hasattr(error, "error_dict"):
        for field, errors in error.error_dict.items():
            form.add_error(field if field in form.fields else None, errors)
    else:
        form.add_error(None, error)


class _MembershipFormView(_FormView):
    """Shared by the three screens: the eligibility warnings and the service's errors go on the form."""

    header_icon = "group"
    warnings: list[str] | None = None

    def attempt(self, request: HttpRequest, action: Any, done: str) -> HttpResponse | None:
        try:
            action()
        except edit.NotEligible as failed:
            self.warnings = [str(reason) for reason in failed.reasons]
            self.form.add_error("note", _("The holder does not meet every check: give a note to go ahead anyway."))
            return None
        except ValidationError as error:
            _show_errors(self.form, error)
            return None
        messages.success(request, done)
        return redirect(self.back)

    def confirmed_lapse(
        self, request: HttpRequest, membership_type: MembershipType, status: str, latest_end: datetime.date
    ) -> bool:
        """False, with a warning and a box to tick, when what is being saved would lapse at the next daily run and
        staff have not confirmed it."""
        lapses = edit.lapses_on(membership_type, status, latest_end)
        if lapses is None:
            return True
        self.form.fields["confirm_ended"] = forms.BooleanField(label=_("Save anyway"), required=False)
        if request.POST.get("confirm_ended"):
            return True
        labels = status_labels()
        warning = _(
            "The latest term ends on %(end)s and its grace period (days: %(days)s) is over. Saved as it is, the "
            "membership stays %(status)s only until the daily job runs just after midnight, which moves it to "
            "%(lapsed)s as of %(date)s. If it has been renewed, enter the current term's dates."
        )
        self.warnings = [
            warning
            % {
                "end": date_format(latest_end),
                "days": membership_type.grace_days,
                "status": labels[status],
                "lapsed": labels[Status.LAPSED],
                "date": date_format(lapses),
            }
        ]
        self.form.add_error("confirm_ended", _("Tick this to save the term although it is over."))
        return False

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context["warnings"] = self.warnings
        return context


# --- adding a membership ---


class MembershipForm(forms.Form):
    type = forms.ModelChoiceField(MembershipType.objects.none(), label=_("Membership type"))
    association = forms.ModelChoiceField(
        Organization.objects.none(),
        label=_("With"),
        required=False,
        help_text=_("Leave empty for this association."),
    )
    status = forms.ChoiceField(label=_("Starting status"))
    joined_on = forms.DateField(label=_("Joined"), widget=DATE)
    term_end = forms.DateField(label=_("First term ends"), required=False, widget=DATE, help_text=END_HELP)
    note = forms.CharField(label=_("Note"), required=False, widget=NOTE_BOX, help_text=NOTE_HELP)

    def __init__(self, subject: Subject, holder: Person | Organization, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        types = [t.pk for t in MembershipType.objects.filter(active=True) if t.holds(holder)]
        self.fields["type"].queryset = MembershipType.objects.filter(pk__in=types).order_by("label")
        associations = Organization.objects.filter(kind=Organization.Kind.ASSOCIATION).order_by("name")
        self.fields["association"].queryset = scoped(subject, "organizations", associations)
        labels = status_labels()
        self.fields["status"].choices = [(s.value, labels[s]) for s in edit.STARTING]
        self.fields["status"].initial = Status.ACTIVE
        self.fields["joined_on"].initial = edit.today()


class MembershipAddView(_MembershipFormView):
    model: type[Person] | type[Organization] = Person

    def get_page_title(self) -> str:
        return str(_("Add membership"))

    def prepare(self, request: HttpRequest, **kwargs: Any) -> None:
        self.subject = require(request, "memberships.add_membership", "memberships.add_membershipterm")
        self.record = find(self.subject, self.model, kwargs["pk"])
        if self.model is Organization:
            self.list_url_name, self.list_label = "open_ams_people:organizations", _("Organizations")
        self.form = MembershipForm(self.subject, self.record, request.POST if request.method == "POST" else None)

    def save(self, request: HttpRequest) -> HttpResponse | None:
        values = self.form.cleaned_data

        end = values["term_end"] or term_end(values["type"], values["joined_on"])
        if not self.confirmed_lapse(request, values["type"], values["status"], end):
            return None

        def action() -> None:
            edit.create_membership(
                self.record,
                values["type"],
                by=self.subject,
                joined_on=values["joined_on"],
                status=values["status"],
                association=values["association"],
                term_end=values["term_end"],
                note=values["note"],
            )

        return self.attempt(request, action, _("Membership added."))


# --- starting an application for a person (#183, D-0201) ---

START, SUBMIT = "start", "submit"


class ApplicationTypeForm(forms.Form):
    type = forms.ModelChoiceField(MembershipType.objects.none(), label=_("Membership type"))

    def __init__(self, person: Person, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        available = [
            t.pk
            for t in MembershipType.objects.filter(active=True)
            if t.holds(person) and applications.blocked(person, t, by_staff=True) is None
        ]
        self.fields["type"].queryset = MembershipType.objects.filter(pk__in=available).order_by("label")


def _why_no_types() -> str:
    """Why step one has nothing to offer."""
    active = MembershipType.objects.filter(active=True)
    if not active:
        return str(_("There is no active membership type yet."))
    if not any(t.holds(Person()) for t in active):
        return str(_("No active membership type can be held by a person."))
    return str(_("This person already holds, or has applied for, every membership type a person can hold."))


def _type_settings_url(subject: Subject) -> str:
    """The membership type settings, for staff who may change them."""
    may = can(subject, "memberships.add_membershiptype") or can(subject, "memberships.change_membershiptype")
    return reverse("membership_types:index") if may else ""


NOT_ONLINE = _(
    "This type takes no online applications, so the person cannot be invited to finish one: submit it on their behalf."
)
NONE_ONLINE = _(
    "None of these types takes online applications, so the person cannot be invited to finish one: you can only "
    "submit an application on their behalf."
)


class ApplicationTypeView(_FormView):
    """Step one: which membership type the application is for."""

    header_icon = "group"
    template_name = "memberships/staff/application_type.html"

    def get_page_title(self) -> str:
        return str(_("Start an application"))

    def prepare(self, request: HttpRequest, **kwargs: Any) -> None:
        self.subject = require(request, "memberships.add_application")
        self.record = find(self.subject, Person, kwargs["pk"])
        self.form = ApplicationTypeForm(self.record, request.POST if request.method == "POST" else None)

    def save(self, request: HttpRequest) -> HttpResponse | None:
        url = reverse(
            "open_ams_memberships:application_start", args=[self.record.pk, self.form.cleaned_data["type"].code]
        )
        return redirect(url)

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        types = self.form.fields["type"].queryset
        empty = not types.exists()
        none_online = not empty and not types.filter(applications_open=True).exists()
        context["empty_reason"] = _why_no_types() if empty else ""
        context["warnings"] = [NONE_ONLINE] if none_online else None
        context["settings_url"] = _type_settings_url(self.subject) if empty or none_online else ""
        return context


class StaffApplicationForm(ApplicationForm):
    """The portal's application form, every answer optional (what staff do not know the person fills in), with the
    choice between inviting the person to finish it and submitting it for them."""

    mode = forms.ChoiceField(
        label=_("What to do"),
        choices=(
            (START, _("Invite the person to review and send it in the portal")),
            (SUBMIT, _("Submit it on the person's behalf (for example from a paper form)")),
        ),
        initial=START,
        widget=forms.RadioSelect,
    )

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            if name != "mode":
                field.required = False
        self.order_fields(["mode"])
        if not kwargs["membership_type"].applications_open:
            self.fields["mode"].choices = [c for c in self.fields["mode"].choices if c[0] == SUBMIT]
            self.fields["mode"].initial = SUBMIT


class ApplicationStartView(_FormView):
    """Step two: the answers staff know, then invite the person or submit for them."""

    header_icon = "group"

    def get_page_title(self) -> str:
        return str(_("Start an application: %(type)s") % {"type": self.membership_type.label})

    def prepare(self, request: HttpRequest, **kwargs: Any) -> None:
        self.subject = require(request, "memberships.add_application")
        self.record = find(self.subject, Person, kwargs["pk"])
        self.membership_type = MembershipType.objects.filter(code=kwargs["code"], active=True).first()
        if self.membership_type is None:
            raise Http404
        self.form = StaffApplicationForm(
            request.POST if request.method == "POST" else None,
            membership_type=self.membership_type,
            subject=self.subject,
        )

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context["warnings"] = None if self.membership_type.applications_open else [NOT_ONLINE]
        return context

    def save(self, request: HttpRequest) -> HttpResponse | None:
        form = self.form
        answers = form.values("answer", form.question_keys)
        custom = form.values("custom", form.custom_keys)
        try:
            if form.cleaned_data["mode"] == SUBMIT:
                applications.submit_for(
                    self.record, self.membership_type, by=self.subject, answers=answers, custom=custom
                )
                done = _("The application was submitted.")
            else:
                base = invitations.base_url_for(request)
                applications.start(
                    self.record,
                    self.membership_type,
                    by=self.subject,
                    base_url=base,
                    answers=answers,
                    custom=custom,
                )
                done = _("The application was started and the person was invited to finish it.")
        except ValidationError as error:
            _errors_to_form(form, error)
            return None
        messages.success(request, done)
        return redirect(self.back)


# --- terms ---


class TermForm(forms.Form):
    granted = forms.ChoiceField(label=_("Granted by"))
    start_date = forms.DateField(label=_("Starts"), widget=DATE)
    end_date = forms.DateField(label=_("Ends"), required=False, widget=DATE, help_text=END_HELP)
    note = forms.CharField(label=_("Note"), required=False, widget=NOTE_BOX, help_text=NOTE_HELP)

    def __init__(self, membership: Membership, *args: Any, renew: bool = False, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        labels = dict(MembershipTerm.Granted.choices)
        self.fields["granted"].choices = [(g.value, labels[g]) for g in edit.BY_HAND]
        self.fields["granted"].initial = MembershipTerm.Granted.RENEWAL
        start, end = next_term_dates(membership)
        self.fields["start_date"].initial = start
        rule = _("Leave empty for the end the term rule gives (%(end)s from %(start)s).")
        self.fields["end_date"].help_text = rule % {"end": end, "start": start}
        if renew:
            self.fields["end_date"].initial = end
            self.fields["end_date"].help_text = _(
                "Filled in from the term rule. If you change the start, clear this for the rule's end."
            )


class _TermView(_MembershipFormView):
    membership: Membership

    @property
    def back(self) -> str:
        holder = self.membership.holder
        return record_url(holder)

    def holder_page(self, membership: Membership) -> None:
        self.membership = membership
        self.record = membership.holder
        if isinstance(self.record, Organization):
            self.list_url_name, self.list_label = "open_ams_people:organizations", _("Organizations")


def _latest_end(membership: Membership, end: datetime.date, *, without: int | None = None) -> datetime.date:
    """The membership's latest term end once a term ending on ``end`` is saved."""
    others = membership.terms.exclude(pk=without).values_list("end_date", flat=True)
    return max([end, *others])


def _will_move(membership: Membership) -> str:
    """The status to warn about; none when a move is already scheduled, since the daily job then leaves it alone."""
    scheduled = membership.status_changes.filter(state=StatusChange.State.SCHEDULED)
    return "" if scheduled.exists() else membership.status


class TermAddView(_TermView):
    renew = False

    def get_page_title(self) -> str:
        title = _("Renew %(type)s") if self.renew else _("Add a term to %(type)s")
        return str(title % {"type": self.membership.type.label})

    def prepare(self, request: HttpRequest, **kwargs: Any) -> None:
        self.subject = require(request, "memberships.view_membership", "memberships.add_membershipterm")
        self.holder_page(_membership(self.subject, kwargs["pk"]))
        if self.membership.status in edit.NOT_ADMITTED:
            raise PermissionDenied
        if self.renew and (self.membership.status not in edit.RENEWABLE or self.membership.latest_term() is None):
            raise PermissionDenied
        data = request.POST if request.method == "POST" else None
        self.form = TermForm(self.membership, data, renew=self.renew)

    def save(self, request: HttpRequest) -> HttpResponse | None:
        values = self.form.cleaned_data

        end = values["end_date"] or term_end(self.membership.type, values["start_date"])
        latest = _latest_end(self.membership, end)
        if not self.confirmed_lapse(request, self.membership.type, _will_move(self.membership), latest):
            return None

        def action() -> None:
            edit.add_term(
                self.membership,
                by=self.subject,
                granted=values["granted"],
                start=values["start_date"],
                end=values["end_date"],
                note=values["note"],
            )

        return self.attempt(request, action, _("Membership renewed.") if self.renew else _("Term added."))


class TermChangeForm(forms.ModelForm):
    class Meta:
        model = MembershipTerm
        fields = ("start_date", "end_date", "note")
        widgets: ClassVar = {"start_date": DATE, "end_date": DATE, "note": NOTE_BOX}


class TermEditView(_TermView):
    def get_page_title(self) -> str:
        return str(_("Correct a term of %(type)s") % {"type": self.membership.type.label})

    def prepare(self, request: HttpRequest, **kwargs: Any) -> None:
        self.subject = require(request, "memberships.view_membershipterm", "memberships.change_membershipterm")
        rows = scoped(self.subject, "membership_terms", MembershipTerm.objects.select_related("membership"))
        self.term = rows.filter(pk=kwargs["pk"]).first()
        if self.term is None:
            raise Http404
        self.holder_page(_membership(self.subject, self.term.membership_id))
        data = request.POST if request.method == "POST" else None
        # The form edits a copy, so a refused save leaves the term as it was.
        self.form = TermChangeForm(data, instance=MembershipTerm.objects.get(pk=self.term.pk))
        self.used = edit.in_use(self.term)
        if self.used:
            for name in ("start_date", "end_date"):
                self.form.fields[name].disabled = True
            linked = _("The dates cannot change: the term is linked to %(records)s.")
            self.warnings = [linked % {"records": ", ".join(self.used)}]

    def save(self, request: HttpRequest) -> HttpResponse | None:
        values = self.form.cleaned_data
        dates = {} if self.used else {"start_date": values["start_date"], "end_date": values["end_date"]}

        if dates and "end_date" in self.form.changed_data:
            latest = _latest_end(self.membership, values["end_date"], without=self.term.pk)
            if not self.confirmed_lapse(request, self.membership.type, _will_move(self.membership), latest):
                return None

        def action() -> None:
            edit.change_term(self.term, by=self.subject, note=values["note"], **dates)

        return self.attempt(request, action, _("Term saved."))
