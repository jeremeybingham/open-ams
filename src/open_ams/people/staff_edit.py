# SPDX-License-Identifier: AGPL-3.0-or-later
"""Staff screens that add and change people, organizations, their contact points and relationships (#181).

The forms hold only the fields the staff user may edit (D-0106) and save through ``open_ams.people.edit``, which
checks the action permission, the record scopes and the field policy again. A record the user may not see is a 404;
an action they may not take is refused (``PermissionDenied``).
"""

import datetime
import zoneinfo
from collections.abc import Callable
from typing import Any

from django import forms
from django.conf import settings
from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Q
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from django.views.generic import TemplateView
from wagtail.admin.views.generic.base import WagtailAdminTemplateMixin

from open_ams.people import edit
from open_ams.people import forms as people_forms
from open_ams.people.models import DuplicatePair, Organization, Person, Relationship, RelationshipRole
from open_ams.permissions import Subject, can, can_see, scoped, staff

# How many organizations the relationship form offers before it asks to narrow the search.
ORGANIZATION_CHOICES = 100
# How many people a person search lists.
SEARCH_ROWS = 25


def today() -> datetime.date:
    return datetime.datetime.now(zoneinfo.ZoneInfo(settings.ASSOCIATION_TIME_ZONE)).date()


def require(request: HttpRequest, *permissions: str) -> Subject:
    subject = staff(request.user)
    if not all(can(subject, p) for p in permissions):
        raise PermissionDenied
    return subject


def record_url(record: Person | Organization) -> str:
    if isinstance(record, Person):
        return reverse("open_ams_people:member", args=[record.pk])
    return reverse("open_ams_people:organization", args=[record.pk])


def record_name(subject: Subject, record: Person | Organization) -> str:
    if isinstance(record, Person):
        return record.display_name if can_see(subject, "people", "name") else str(_("Person"))
    return record.name if can_see(subject, "organizations", "name") else str(_("Organization"))


def find(subject: Subject, model: type[Person] | type[Organization], pk: int) -> Any:
    source = "people" if model is Person else "organizations"
    if not can(subject, f"people.view_{model._meta.model_name}"):
        raise PermissionDenied
    record = scoped(subject, source, model.objects.all()).filter(pk=pk).first()
    if record is None:
        raise Http404
    return record


def search_people(subject: Subject, text: str, url_for: Callable[[Person], str]) -> list[dict[str, Any]]:
    """The people a staff user may pick, for ``people/staff/person_search.html``: every word of ``text`` in the name,
    or ``text`` as the member number, each only when the user may see that field. ``url_for`` gives a row's link."""
    query = Q(pk__in=[])
    if text and can_see(subject, "people", "name"):
        words = Q()
        for word in text.split():
            words &= Q(given_name__icontains=word) | Q(family_name__icontains=word) | Q(preferred_name__icontains=word)
        query |= words
    sees_number = can_see(subject, "people", "member_number")
    if text and sees_number:
        query |= Q(member_number__iexact=text)
    people = scoped(subject, "people", Person.objects.filter(query)).order_by("family_name", "given_name", "pk")
    return [
        {
            "name": record_name(subject, person),
            "number": person.member_number if sees_number else None,
            "url": url_for(person),
        }
        for person in people[:SEARCH_ROWS]
    ]


class _FormView(WagtailAdminTemplateMixin, TemplateView):
    """A form page under a person or an organization (or under a list, when adding one)."""

    template_name = "people/staff/form.html"
    header_icon = "user"
    record: Person | Organization | None = None
    list_url_name = "open_ams_people:list"
    list_label = _("People")
    form: Any = None
    search: dict[str, Any] | None = None

    def prepare(self, request: HttpRequest, **kwargs: Any) -> None:
        raise NotImplementedError

    def save(self, request: HttpRequest) -> HttpResponse | None:
        raise NotImplementedError

    @property
    def back(self) -> str:
        return record_url(self.record) if self.record is not None else reverse(self.list_url_name)

    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        self.prepare(request, **kwargs)
        return super().get(request, *args, **kwargs)

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        self.prepare(request, **kwargs)
        if (self.form is None or self.form.is_valid()) and (done := self.save(request)):
            return done
        return self.render_to_response(self.get_context_data(**kwargs))

    def get_breadcrumbs_items(self) -> list[dict[str, Any]]:
        items = [
            {"url": reverse("wagtailadmin_home"), "label": _("Home")},
            {"url": reverse(self.list_url_name), "label": self.list_label},
        ]
        if self.record is not None:
            items.append({"url": record_url(self.record), "label": record_name(self.subject, self.record)})
        return [*items, {"url": "", "label": self.get_page_title()}]

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context.update(form=self.form, back=self.back, search=self.search)
        return context


# --- people and organizations ---


class _DetailsView(_FormView):
    model: type[Person] | type[Organization] = Person

    def prepare(self, request: HttpRequest, **kwargs: Any) -> None:
        name = self.model._meta.model_name
        if "pk" in kwargs:
            self.subject = require(request, f"people.view_{name}", f"people.change_{name}")
            self.record = find(self.subject, self.model, kwargs["pk"])
            instance = self.record
        else:
            self.subject = require(request, f"people.view_{name}", f"people.add_{name}")
            instance = self.model()
        self.form = people_forms.details_form(
            self.subject, instance, request.POST if request.method == "POST" else None
        )
        if self.form is None:
            raise PermissionDenied

    def save(self, request: HttpRequest) -> HttpResponse | None:
        adding = self.record is None
        record = people_forms.save_details(self.form, self.subject)
        if record is None:
            return None
        messages.success(request, _("Added.") if adding else _("Saved."))
        if adding and isinstance(record, Person) and _has_open_duplicates(record):
            messages.warning(request, _("This person may be a duplicate of someone already here: see Duplicates."))
        return redirect(record_url(record))


def _has_open_duplicates(person: Person) -> bool:
    pairs = DuplicatePair.objects.filter(status=DuplicatePair.Status.OPEN)
    return pairs.filter(Q(person_a=person) | Q(person_b=person)).exists()


class PersonAddView(_DetailsView):
    page_title = _("Add a person")


class PersonEditView(_DetailsView):
    page_title = _("Edit details")


class OrganizationAddView(_DetailsView):
    model = Organization
    page_title = _("Add an organization")
    header_icon = "group"
    list_url_name = "open_ams_people:organizations"
    list_label = _("Organizations")


class OrganizationEditView(OrganizationAddView):
    page_title = _("Edit details")


# --- contact points ---


OWNERS: dict[str, type[Person] | type[Organization]] = {"person": Person, "organization": Organization}


def _kind(key: str) -> people_forms.Kind:
    kind = people_forms.KINDS.get(key)
    if kind is None:
        raise Http404
    return kind


def _contact_row(subject: Subject, kind: people_forms.Kind, pk: int) -> Any:
    row = scoped(subject, kind.key, kind.model.objects.select_related("person", "organization", "type"))
    row = row.filter(pk=pk).first()
    if row is None:
        raise Http404
    owner = row.person if row.person_id else row.organization
    return row, find(subject, type(owner), owner.pk)


class _OwnerLists(_FormView):
    def owner_list(self) -> None:
        if isinstance(self.record, Organization):
            self.list_url_name, self.list_label, self.header_icon = (
                "open_ams_people:organizations",
                _("Organizations"),
                "group",
            )


class ContactView(_OwnerLists):
    """Add a contact point to a person or an organization, or edit one."""

    def prepare(self, request: HttpRequest, **kwargs: Any) -> None:
        self.kind = _kind(kwargs["kind"])
        name = self.kind.model._meta.model_name
        self.subject = staff(request.user)
        if "pk" in kwargs:
            self.row, self.record = _contact_row(self.subject, self.kind, kwargs["pk"])
            require(request, f"people.change_{name}")
            self.page_title = self.kind.titles[1]
        else:
            model = OWNERS.get(kwargs["owner"])
            if model is None:
                raise Http404
            self.record = find(self.subject, model, kwargs["owner_pk"])
            require(request, f"people.add_{name}")
            if not people_forms.can_add(self.subject, self.kind):
                raise PermissionDenied
            self.row = self.kind.model(**{kwargs["owner"]: self.record})
            self.page_title = self.kind.titles[0]
        self.owner_list()
        data = request.POST if request.method == "POST" else None
        self.form = people_forms.contact_form(self.subject, self.kind, self.row, data)
        if self.form is None:
            raise PermissionDenied

    def save(self, request: HttpRequest) -> HttpResponse | None:
        if people_forms.save_contact(self.form, self.subject) is None:
            return None
        messages.success(request, _("Saved."))
        return redirect(self.back)


class ContactRemoveView(_OwnerLists):
    template_name = "people/staff/confirm.html"

    def prepare(self, request: HttpRequest, **kwargs: Any) -> None:
        self.kind = _kind(kwargs["kind"])
        self.subject = staff(request.user)
        self.row, self.record = _contact_row(self.subject, self.kind, kwargs["pk"])
        require(request, f"people.delete_{self.kind.model._meta.model_name}")
        if not people_forms.can_add(self.subject, self.kind):
            raise PermissionDenied
        self.page_title = self.kind.titles[2]
        self.owner_list()

    def save(self, request: HttpRequest) -> HttpResponse | None:
        edit.remove_contact(self.row, by=self.subject)
        messages.success(request, _("Removed."))
        return redirect(self.back)

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context.update(
            text=self.kind.text(self.row, lambda key: can_see(self.subject, self.kind.key, key)),
            button=_("Remove"),
        )
        return context


# --- relationships (D-0027) ---


class RelationshipForm(forms.Form):
    organization = forms.ModelChoiceField(label=_("Organization"), queryset=Organization.objects.none())
    role = forms.ModelChoiceField(label=_("Role"), queryset=RelationshipRole.objects.filter(active=True))
    start_date = forms.DateField(
        label=_("Start date"), required=False, widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")
    )
    is_primary = forms.BooleanField(
        label=_("Primary"),
        required=False,
        help_text=_("The person's main organization. A current primary relationship stops being primary."),
    )


class RelationshipAddView(_FormView):
    """Start a relationship between the person and an organization. ``q`` narrows the organizations offered."""

    page_title = _("Add a relationship")

    def prepare(self, request: HttpRequest, **kwargs: Any) -> None:
        self.subject = require(request, "people.view_organization", "people.add_relationship")
        self.record = find(self.subject, Person, kwargs["person_pk"])
        text = request.GET.get("q", "").strip()
        organizations = scoped(self.subject, "organizations", Organization.objects.all()).order_by("name", "pk")
        if text:
            organizations = organizations.filter(name__icontains=text)
        if request.method != "POST":
            # Offer the first ones only; a longer list asks for a narrower search. A POST accepts any in scope.
            organizations = organizations.filter(
                pk__in=list(organizations.values_list("pk", flat=True)[:ORGANIZATION_CHOICES])
            )
        self.search = {"q": text, "label": _("Find an organization"), "limit": ORGANIZATION_CHOICES}
        self.form = RelationshipForm(
            request.POST if request.method == "POST" else None, initial={"start_date": today()}
        )
        self.form.fields["organization"].queryset = organizations

    def save(self, request: HttpRequest) -> HttpResponse | None:
        data = self.form.cleaned_data
        try:
            edit.add_relationship(
                self.record,
                data["organization"],
                by=self.subject,
                role=data["role"],
                start_date=data["start_date"],
                is_primary=data["is_primary"],
            )
        except ValidationError as error:
            people_forms.custom_errors(self.form, error)
            return None
        messages.success(request, _("Added."))
        return redirect(self.back)


class _OrganizationRelationship(_FormView):
    header_icon = "group"
    list_url_name = "open_ams_people:organizations"
    list_label = _("Organizations")

    def organization(self, request: HttpRequest, pk: int) -> None:
        self.subject = require(request, "people.view_person", "people.add_relationship")
        self.record = find(self.subject, Organization, pk)


class OrganizationPersonSearchView(_OrganizationRelationship):
    """From an organization's page: find the person, then on to the relationship form."""

    template_name = "people/staff/person_search.html"
    page_title = _("Add a person")

    def prepare(self, request: HttpRequest, **kwargs: Any) -> None:
        self.organization(request, kwargs["organization_pk"])

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        raise Http404

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        text = self.request.GET.get("q", "").strip()
        url = "open_ams_people:organization_person_add"
        found = search_people(self.subject, text, lambda p: reverse(url, args=[self.record.pk, p.pk]))
        context.update(q=text, found=found, limit=SEARCH_ROWS, add_label=_("Add to the organization"))
        return context


class OrganizationPersonAddView(_OrganizationRelationship):
    """Start the relationship between the person found and the organization."""

    def prepare(self, request: HttpRequest, **kwargs: Any) -> None:
        self.organization(request, kwargs["organization_pk"])
        self.person = find(self.subject, Person, kwargs["person_pk"])
        self.form = RelationshipForm(
            request.POST if request.method == "POST" else None, initial={"start_date": today()}
        )
        del self.form.fields["organization"]

    def get_page_title(self) -> str:
        return str(_("Add %(name)s") % {"name": record_name(self.subject, self.person)})

    def save(self, request: HttpRequest) -> HttpResponse | None:
        data = self.form.cleaned_data
        try:
            edit.add_relationship(
                self.person,
                self.record,
                by=self.subject,
                role=data["role"],
                start_date=data["start_date"],
                is_primary=data["is_primary"],
            )
        except ValidationError as error:
            people_forms.custom_errors(self.form, error)
            return None
        messages.success(request, _("Added."))
        return redirect(self.back)


class RelationshipEndForm(forms.Form):
    end_date = forms.DateField(label=_("End date"), widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"))


class RelationshipEndView(_FormView):
    page_title = _("End a relationship")

    def prepare(self, request: HttpRequest, **kwargs: Any) -> None:
        self.subject = require(request, "people.change_relationship")
        rows = scoped(self.subject, "relationships", Relationship.objects.select_related("person", "organization"))
        self.row = rows.filter(pk=kwargs["pk"], end_date__isnull=True).first()
        if self.row is None:
            raise Http404
        self.record = find(self.subject, Person, self.row.person_id)
        self.form = RelationshipEndForm(
            request.POST if request.method == "POST" else None, initial={"end_date": today()}
        )

    def save(self, request: HttpRequest) -> HttpResponse | None:
        try:
            edit.end_relationship(self.row, by=self.subject, end_date=self.form.cleaned_data["end_date"])
        except ValidationError as error:
            people_forms.custom_errors(self.form, error)
            return None
        messages.success(request, _("The relationship was ended."))
        return redirect(self.back)
