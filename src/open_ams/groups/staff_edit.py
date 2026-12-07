# SPDX-License-Identifier: AGPL-3.0-or-later
"""Staff screens that add and change groups and their terms (#186): add or edit a group, find a person and add them to
a group, add a person to a group from the member page, correct or end a term, take a person out of a group.

They save through ``open_ams.groups.edit``, which checks the action permissions, the record scopes and the field
policy again. A record the user may not see is a 404; an action they may not take is refused.
"""

from typing import Any

from django import forms
from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Q
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext_lazy as _

from open_ams.groups import edit
from open_ams.groups.models import Group, GroupMembership, GroupType, Position
from open_ams.people.models import Person
from open_ams.people.staff_edit import _FormView, record_name, require
from open_ams.permissions import Subject, can_edit, can_see, scoped

SEARCH_ROWS = 25
TERM_SOURCE = "group_memberships"
DATE = forms.DateInput(attrs={"type": "date"})


def _group(subject: Subject, pk: int) -> Group:
    group = scoped(subject, "groups", Group.objects.select_related("type")).filter(pk=pk).first()
    if group is None:
        raise Http404
    return group


def _person(subject: Subject, pk: int) -> Person:
    person = scoped(subject, "people", Person.objects.all()).filter(pk=pk).first()
    if person is None:
        raise Http404
    return person


def _term(subject: Subject, pk: int) -> GroupMembership:
    rows = scoped(subject, TERM_SOURCE, GroupMembership.objects.select_related("group", "person", "position"))
    term = rows.filter(pk=pk).first()
    if term is None:
        raise Http404
    return term


def _show_errors(form: forms.Form, error: ValidationError) -> None:
    if hasattr(error, "error_dict"):
        for field, errors in error.error_dict.items():
            form.add_error(field if field in form.fields else None, errors)
    else:
        form.add_error(None, error)


class _GroupFormView(_FormView):
    """A form page under the groups list, a group, or (when ``?next=`` says so) the member page it came from."""

    header_icon = "group"
    list_url_name = "open_ams_groups:list"
    list_label = _("Groups")
    group: Group | None = None

    @property
    def back(self) -> str:
        target = self.request.GET.get("next", "")
        if target and url_has_allowed_host_and_scheme(target, allowed_hosts={self.request.get_host()}):
            return target
        if self.group is not None:
            return reverse("open_ams_groups:group", args=[self.group.pk])
        return reverse(self.list_url_name)

    def get_breadcrumbs_items(self) -> list[dict[str, Any]]:
        items = [
            {"url": reverse("wagtailadmin_home"), "label": _("Home")},
            {"url": reverse(self.list_url_name), "label": self.list_label},
        ]
        if self.group is not None:
            items.append({"url": reverse("open_ams_groups:group", args=[self.group.pk]), "label": self.group.name})
        return [*items, {"url": "", "label": self.get_page_title()}]

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context["back"] = self.back
        return context

    def attempt(self, request: HttpRequest, action: Any, done: str) -> HttpResponse | None:
        try:
            result = action()
        except ValidationError as error:
            _show_errors(self.form, error)
            return None
        messages.success(request, done)
        self.result = result
        return redirect(self.back)


# --- groups ---


class GroupForm(forms.Form):
    name = forms.CharField(label=_("Name"))
    type = forms.ModelChoiceField(GroupType.objects.none(), label=_("Type"))
    parent = forms.ModelChoiceField(Group.objects.none(), label=_("Part of"), required=False)
    description = forms.CharField(label=_("Description"), required=False, widget=forms.Textarea(attrs={"rows": 3}))
    start_date = forms.DateField(label=_("Started"), required=False, widget=DATE)
    end_date = forms.DateField(
        label=_("Ended"), required=False, widget=DATE, help_text=_("Leave empty while the group is active.")
    )
    visibility = forms.ChoiceField(label=_("Who sees it"), choices=Group.Visibility.choices)

    def __init__(self, subject: Subject, instance: Group | None, *args: Any, **kwargs: Any) -> None:
        if instance is not None:
            kwargs.setdefault(
                "initial",
                {name: getattr(instance, name) for name in edit.GROUP_FIELDS}
                | {"type": instance.type_id, "parent": instance.parent_id},
            )
        super().__init__(*args, **kwargs)
        types = GroupType.objects.filter(Q(active=True) | Q(pk=instance.type_id if instance else None))
        self.fields["type"].queryset = types
        groups = scoped(subject, "groups", Group.objects.order_by("name", "pk"))
        self.fields["parent"].queryset = groups.exclude(pk=instance.pk) if instance else groups
        # Only the fields this user may edit (D-0106); a parent goes with the type.
        for name in edit.GROUP_FIELDS:
            if not can_edit(subject, "groups", edit.ALIASES.get(name, name)):
                del self.fields[name]


class GroupEditView(_GroupFormView):
    def get_page_title(self) -> str:
        return str(_("Edit %(name)s") % {"name": self.group.name}) if self.group else str(_("Add a group"))

    def prepare(self, request: HttpRequest, **kwargs: Any) -> None:
        if "pk" in kwargs:
            self.subject = require(request, "groups.view_group", "groups.change_group")
            self.group = _group(self.subject, kwargs["pk"])
        else:
            self.subject = require(request, "groups.view_group", "groups.add_group")
        self.request = request
        self.form = GroupForm(self.subject, self.group, request.POST if request.method == "POST" else None)
        if not self.form.fields:
            raise PermissionDenied

    def save(self, request: HttpRequest) -> HttpResponse | None:
        values = dict(self.form.cleaned_data)
        if self.group is None:
            done = self.attempt(request, lambda: edit.create_group(by=self.subject, values=values), _("Group added."))
            if done is not None:
                return redirect("open_ams_groups:group", self.result.pk)
            return None
        return self.attempt(
            request, lambda: edit.change_group(self.group, by=self.subject, values=values), _("Group saved.")
        )


# --- adding a person to a group ---


class MemberSearchView(_GroupFormView):
    """Find the person to add: by name or member number, then on to the term form."""

    template_name = "groups/staff/member_search.html"

    def get_page_title(self) -> str:
        return str(_("Add a person to %(name)s") % {"name": self.group.name})

    def prepare(self, request: HttpRequest, **kwargs: Any) -> None:
        self.subject = require(request, "groups.view_group", "groups.add_groupmembership", "people.view_person")
        self.group = _group(self.subject, kwargs["pk"])
        self.request = request

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        raise Http404

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        text = self.request.GET.get("q", "").strip()
        found = []
        if text:
            query = Q(member_number=text)
            if can_see(self.subject, "people", "name"):
                query |= Q(given_name__icontains=text) | Q(family_name__icontains=text)
            people = scoped(self.subject, "people", Person.objects.filter(query)).order_by("family_name", "pk")
            for person in people[:SEARCH_ROWS]:
                found.append(
                    {
                        "name": record_name(self.subject, person),
                        "number": person.member_number if can_see(self.subject, "people", "member_number") else None,
                        "url": reverse("open_ams_groups:member_add", args=[self.group.pk, person.pk]),
                    }
                )
        context.update(q=text, found=found, limit=SEARCH_ROWS)
        return context


class TermForm(forms.Form):
    group = forms.ModelChoiceField(Group.objects.none(), label=_("Group"))
    position = forms.ModelChoiceField(Position.objects.none(), label=_("Position"))
    start_date = forms.DateField(label=_("From"), required=False, widget=DATE, help_text=_("Empty: today."))
    end_date = forms.DateField(
        label=_("To"), required=False, widget=DATE, help_text=_("Leave empty while the term has no end.")
    )

    def __init__(
        self,
        subject: Subject,
        *args: Any,
        group: Group | None = None,
        term: GroupMembership | None = None,
        **kwargs: Any,
    ) -> None:
        if term is not None:
            kwargs["initial"] = {"position": term.position_id, "start_date": term.start_date, "end_date": term.end_date}
        super().__init__(*args, **kwargs)
        keep = term.position_id if term else None
        self.fields["position"].queryset = Position.objects.filter(Q(active=True) | Q(pk=keep))
        if group is not None or term is not None:
            del self.fields["group"]
        else:
            open_groups = scoped(subject, "groups", Group.objects.order_by("name", "pk"))
            self.fields["group"].queryset = open_groups.filter(Q(end_date__isnull=True) | Q(end_date__gte=edit.today()))
        if term is not None:
            self.fields["start_date"].help_text = ""
        for name in edit.TERM_FIELDS:
            if name in self.fields and not can_edit(subject, TERM_SOURCE, name):
                del self.fields[name]


class MemberAddView(_GroupFormView):
    """Give a person a position in a group: from the group (the person is chosen first) or from the member page (the
    group is chosen on the form)."""

    def get_page_title(self) -> str:
        return str(_("Add %(person)s to a group") % {"person": record_name(self.subject, self.person)})

    def prepare(self, request: HttpRequest, **kwargs: Any) -> None:
        self.subject = require(request, "groups.view_group", "groups.add_groupmembership", "people.view_person")
        self.request = request
        self.person = _person(self.subject, kwargs["person"])
        self.record = self.person if "pk" not in kwargs else None
        if "pk" in kwargs:
            self.group = _group(self.subject, kwargs["pk"])
        self.form = TermForm(self.subject, request.POST if request.method == "POST" else None, group=self.group)

    def get_breadcrumbs_items(self) -> list[dict[str, Any]]:
        if self.group is not None:
            return super().get_breadcrumbs_items()
        items = [
            {"url": reverse("wagtailadmin_home"), "label": _("Home")},
            {"url": reverse("open_ams_people:list"), "label": _("People")},
            {
                "url": reverse("open_ams_people:member", args=[self.person.pk]),
                "label": record_name(self.subject, self.person),
            },
        ]
        return [*items, {"url": "", "label": self.get_page_title()}]

    @property
    def back(self) -> str:
        if self.group is None and not self.request.GET.get("next"):
            return reverse("open_ams_people:member", args=[self.person.pk])
        return super().back

    def save(self, request: HttpRequest) -> HttpResponse | None:
        values = self.form.cleaned_data
        group = self.group or values["group"]

        def action() -> GroupMembership:
            return edit.add_member(
                group,
                self.person,
                values["position"],
                by=self.subject,
                start_date=values.get("start_date"),
                end_date=values.get("end_date"),
            )

        return self.attempt(request, action, _("The person was added to the group."))


# --- changing and ending terms ---


class _TermView(_GroupFormView):
    def load(self, request: HttpRequest, pk: int) -> None:
        self.request = request
        self.term = _term(self.subject, pk)
        self.group = _group(self.subject, self.term.group_id)
        self.person = self.term.person

    def title_for(self, text: Any) -> str:
        name = record_name(self.subject, self.person)
        return str(text % {"person": name, "position": self.term.position.label, "group": self.group.name})


class TermEditView(_TermView):
    def get_page_title(self) -> str:
        return self.title_for(_("Correct %(person)s, %(position)s"))

    def prepare(self, request: HttpRequest, **kwargs: Any) -> None:
        self.subject = require(request, "groups.view_group", "groups.change_groupmembership")
        self.load(request, kwargs["pk"])
        self.form = TermForm(
            self.subject, request.POST if request.method == "POST" else None, term=self.term, group=self.group
        )
        if not self.form.fields:
            raise PermissionDenied

    def save(self, request: HttpRequest) -> HttpResponse | None:
        values = self.form.cleaned_data
        given = {name: values[name] for name in ("position", "start_date") if values.get(name)}
        reopen = "end_date" in values and values["end_date"] is None

        def action() -> GroupMembership:
            end = {"end_date": values.get("end_date")} if values.get("end_date") else {}
            return edit.change_term(self.term, by=self.subject, clear_end=reopen, **given, **end)

        return self.attempt(request, action, _("Term saved."))


class EndForm(forms.Form):
    end_date = forms.DateField(label=_("Last day"), widget=DATE)

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.fields["end_date"].initial = edit.today()


class TermEndView(_TermView):
    """The person gives up one position; their other positions in the group stay."""

    def get_page_title(self) -> str:
        return self.title_for(_("End %(position)s for %(person)s"))

    def prepare(self, request: HttpRequest, **kwargs: Any) -> None:
        self.subject = require(request, "groups.view_group", "groups.change_groupmembership")
        self.load(request, kwargs["pk"])
        self.form = EndForm(request.POST if request.method == "POST" else None)

    def save(self, request: HttpRequest) -> HttpResponse | None:
        end = self.form.cleaned_data["end_date"]
        return self.attempt(
            request, lambda: edit.end_term(self.term, by=self.subject, on=end), _("The term was ended.")
        )


class LeaveView(_GroupFormView):
    """The person leaves the group: every term they have in it ends."""

    def get_page_title(self) -> str:
        return str(
            _("Take %(person)s out of %(group)s")
            % {"person": record_name(self.subject, self.person), "group": self.group.name}
        )

    def prepare(self, request: HttpRequest, **kwargs: Any) -> None:
        self.subject = require(request, "groups.view_group", "groups.change_groupmembership")
        self.request = request
        self.group = _group(self.subject, kwargs["pk"])
        self.person = _person(self.subject, kwargs["person"])
        self.form = EndForm(request.POST if request.method == "POST" else None)

    def save(self, request: HttpRequest) -> HttpResponse | None:
        end = self.form.cleaned_data["end_date"]
        return self.attempt(
            request,
            lambda: edit.end_membership(self.group, self.person, by=self.subject, on=end),
            _("The person was taken out of the group."),
        )
