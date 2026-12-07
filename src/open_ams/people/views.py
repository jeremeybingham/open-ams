# SPDX-License-Identifier: AGPL-3.0-or-later
"""Staff screens for people inside the Wagtail admin (D-0017, D-0120): the list of people and the member page.

Every field and row goes through the permission service (D-0106): rows through ``scoped``, columns and fields
through ``can_see``. A field the staff user may not see is not queried, shown or searched on. Opening a member page
leaves an access record (D-0100).
"""

import datetime
import functools
import zoneinfo
from typing import Any

import django_filters
from django.apps import apps
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import FieldDoesNotExist, PermissionDenied
from django.db.models import CharField, F, Func, OuterRef, Q, Subquery, Value
from django.db.models.functions import Lower
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.functional import cached_property
from django.utils.translation import gettext_lazy as _
from django.views.generic import TemplateView
from wagtail.admin.filters import WagtailFilterSet
from wagtail.admin.ui.tables import Column, TitleColumn
from wagtail.admin.views.generic.base import BaseListingView, WagtailAdminTemplateMixin
from wagtail.admin.widgets.button import HeaderButton

from open_ams.core.custom import custom_field_access, definitions_for
from open_ams.history import events_for, record_access
from open_ams.people import forms as people_forms
from open_ams.people.models import (
    Address,
    DuplicatePair,
    EmailAddress,
    Organization,
    Person,
    PersonMerge,
    Phone,
    Relationship,
)
from open_ams.people.staff import OVERVIEW, member_panels
from open_ams.permissions import Access, Subject, can, can_edit, can_see, scoped, staff
from open_ams.reporting import catalogue

VIEW_PERSON = "people.view_person"
HISTORY_ROWS = 50


def _subject(request: HttpRequest) -> Subject:
    subject = staff(request.user)
    if not can(subject, VIEW_PERSON):
        raise PermissionDenied
    return subject


def _home() -> list[dict[str, Any]]:
    return [{"url": reverse("wagtailadmin_home"), "label": _("Home")}]


# The same expression as the trigram index people_person_name_trgm (migration 0003), so a name search uses it.
_NAME_LC = Func(
    F("given_name"),
    Value(" "),
    F("family_name"),
    template="lower(%(expressions)s)",
    arg_joiner=" || ",
    output_field=CharField(),
)


def _preferred(model: type, value: str) -> Subquery:
    """The person's preferred contact point of one kind (any type), or their first one."""
    rows = model.objects.filter(person=OuterRef("pk")).order_by("-is_preferred", "pk").values(value)[:1]
    return Subquery(rows)


def _primary_organization() -> Subquery:
    rows = (
        Relationship.objects.filter(person=OuterRef("pk"), end_date__isnull=True)
        .order_by("-is_primary", "-start_date", "pk")
        .values("organization__name")[:1]
    )
    return Subquery(rows)


# (catalogue path from "people", annotation or None, column). A column shows only when its path is visible.
def _columns() -> list[tuple[str, Any, Column]]:
    return [
        (
            "name",
            None,
            TitleColumn(
                "display_name",
                label=_("Name"),
                sort_key="family_name",
                get_url=lambda person: reverse("open_ams_people:member", args=[person.pk]),
            ),
        ),
        ("member_number", None, Column("member_number", label=_("Member number"), sort_key="member_number")),
        (
            "relationships.organization.name",
            _primary_organization,
            Column("organization_name", label=_("Organization")),
        ),
        ("email_addresses.email", lambda: _preferred(EmailAddress, "email"), Column("email", label=_("Email"))),
        ("phones.number", lambda: _preferred(Phone, "number"), Column("phone", label=_("Phone"))),
        ("addresses.locality", lambda: _preferred(Address, "locality"), Column("locality", label=_("City or town"))),
    ]


_ANNOTATION_NAMES = {
    "relationships.organization.name": "organization_name",
    "email_addresses.email": "email",
    "phones.number": "phone",
    "addresses.locality": "locality",
}
# Ties broken so pages never overlap.
_THEN_BY = {"family_name": ("given_name", "pk"), "member_number": ("pk",)}


class PeopleFilterSet(WagtailFilterSet):
    members = django_filters.ChoiceFilter(
        label=_("Member number"),
        empty_label=_("Everyone"),
        choices=(("with", _("Has a member number")), ("without", _("No member number"))),
        method="filter_members",
    )

    class Meta:
        model = Person
        fields: tuple[str, ...] = ()

    def filter_members(self, queryset: Any, name: str, value: str) -> Any:
        if value == "with":
            return queryset.filter(member_number__isnull=False)
        if value == "without":
            return queryset.filter(member_number__isnull=True)
        return queryset


class PeopleListView(BaseListingView):
    """Every person the staff user may see: search by name, member number or email address; sort; filter."""

    page_title = _("People")
    header_icon = "group"
    paginate_by = 50
    is_searchable = True
    default_ordering = "family_name"
    index_url_name = "open_ams_people:list"
    index_results_url_name = "open_ams_people:list_results"
    filterset_class = PeopleFilterSet
    verbose_name = _("person")
    verbose_name_plural = _("people")

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        self.subject = _subject(request)
        return super().dispatch(request, *args, **kwargs)

    @property
    def breadcrumbs_items(self) -> list[dict[str, Any]]:
        return _home()

    @property
    def header_buttons(self) -> list[HeaderButton]:
        buttons = []
        if can(self.subject, "people.add_person"):
            buttons.append(HeaderButton(_("Add a person"), reverse("open_ams_people:add"), icon_name="plus"))
        if can(self.subject, "people.add_organization") and can(self.subject, "people.view_organization"):
            url = reverse("open_ams_people:organization_add")
            buttons.append(HeaderButton(_("Add an organization"), url, icon_name="plus", priority=1001))
        return buttons

    @cached_property
    def visible(self) -> list[tuple[str, Any, Column]]:
        return [entry for entry in _columns() if can_see(self.subject, "people", entry[0])]

    @property
    def columns(self) -> list[Column]:
        return [column for _path, _annotation, column in self.visible]

    def get_base_queryset(self) -> Any:
        return scoped(self.subject, "people", Person.objects.all())

    def paginate_queryset(self, queryset: Any, page_size: int) -> Any:
        # The columns from related rows are fetched for the page's rows only: annotated on the whole list, PostgreSQL
        # runs their subqueries for every row skipped by the offset too (page 100 of 10,000 took 80 ms instead of 5).
        paginator, page, rows, is_paginated = super().paginate_queryset(queryset, page_size)
        annotations = {_ANNOTATION_NAMES[path]: build() for path, build, _column in self.visible if build}
        rows = list(rows)
        if annotations and rows:
            page_rows = Person.objects.filter(pk__in=[row.pk for row in rows]).annotate(**annotations)
            extra = {values["pk"]: values for values in page_rows.values("pk", *annotations)}
            for row in rows:
                for name in annotations:
                    setattr(row, name, extra[row.pk][name])
        page.object_list = rows
        return paginator, page, rows, is_paginated

    def order_queryset(self, queryset: Any) -> Any:
        if not self.ordering:
            return queryset
        sign = "-" if self.ordering.startswith("-") else ""
        then = _THEN_BY.get(self.ordering.lstrip("-"), ("pk",))
        return queryset.order_by(self.ordering, *(sign + key for key in then))

    def search_queryset(self, queryset: Any) -> Any:
        text = self.search_query.strip()
        if not text:
            return queryset
        condition = Q(pk__in=[])
        if can_see(self.subject, "people", "name"):
            queryset = queryset.annotate(name_lc=_NAME_LC)
            condition |= Q(name_lc__contains=text.lower())
        if can_see(self.subject, "people", "member_number"):
            condition |= Q(member_number=text)
        if "@" in text and can_see(self.subject, "people", "email_addresses.email"):
            emails = scoped(self.subject, "email_addresses", EmailAddress.objects.all())
            matching = emails.annotate(lc=Lower("email")).filter(lc=text.lower(), person__isnull=False)
            condition |= Q(pk__in=matching.values("person"))
        return queryset.filter(condition)


class MemberPageView(WagtailAdminTemplateMixin, TemplateView):
    """One person on one page: header with badges, details, contact points, relationships, custom fields, panels
    from other modules, and the change history."""

    template_name = "people/staff/member_page.html"
    header_icon = "user"

    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        self.subject = _subject(request)
        people = scoped(self.subject, "people", Person.objects.all())
        self.person = people.filter(pk=kwargs["pk"]).first()
        if self.person is None:
            # A merged person's old address leads to the survivor (D-0030).
            merge = PersonMerge.objects.filter(merged_pk=kwargs["pk"]).first()
            if merge is not None and people.filter(pk=merge.survivor_id).exists():
                return redirect("open_ams_people:member", merge.survivor_id)
            raise Http404
        record_access(request.user, "view", obj=self.person)
        return super().get(request, *args, **kwargs)

    def get_page_title(self) -> str:
        return self.person.display_name if self.sees("name") else _("Person")

    @property
    def breadcrumbs_items(self) -> list[dict[str, Any]]:
        return [*_home(), {"url": reverse("open_ams_people:list"), "label": _("People")}]

    def get_breadcrumbs_items(self) -> list[dict[str, Any]]:
        return [*self.breadcrumbs_items, {"url": "", "label": self.get_page_title()}]

    @property
    def header_buttons(self) -> list[HeaderButton]:
        buttons = []
        if can(self.subject, "people.change_person") and people_forms.details_form(self.subject, self.person):
            url = reverse("open_ams_people:edit", args=[self.person.pk])
            buttons.append(HeaderButton(_("Edit details"), url, icon_name="edit"))
        if can(self.subject, "people.merge_person"):
            url = reverse("open_ams_people:merge_with", args=[self.person.pk])
            buttons.append(HeaderButton(_("Merge with…"), url, icon_name="resubmit", priority=1001))
        return buttons

    def sees(self, path: str, source: str = "people") -> bool:
        return can_see(self.subject, source, path)

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        person, request = self.person, self.request
        tabs = {OVERVIEW: {"label": _("Overview"), "panels": []}}
        for panel in member_panels():
            panel_context = panel.context(request, person)
            if panel_context is None:
                continue
            tab = tabs.setdefault(panel.tab, {"label": panel.tab_label, "panels": []})
            tab["panels"].append({"panel": panel, "context": panel_context})
        history = self.history()
        context.update(
            person=person,
            member_number=person.member_number if self.sees("member_number") else None,
            badges=self.badges(),
            details=self.details(),
            contacts=self.contacts(),
            relationships=self.relationships(),
            custom=self.custom_fields(),
            tabs=[{"key": key, **tab} for key, tab in tabs.items()],
            history=history,
        )
        return context

    def badges(self) -> list[dict[str, Any]]:
        badges = []
        if self.person.account_id is not None:
            badges.append({"label": _("Has a login"), "classname": "w-status--primary"})
        if can(self.subject, "people.view_duplicatepair"):
            open_pairs = DuplicatePair.objects.filter(status=DuplicatePair.Status.OPEN).filter(
                Q(person_a=self.person) | Q(person_b=self.person)
            )
            if open_pairs.exists():
                badges.append({"label": _("Possible duplicate"), "classname": "w-status--label"})
        return badges

    def details(self) -> list[tuple[str, Any]]:
        keys = ("prefix", "given_name", "middle_name", "family_name", "suffix", "preferred_name", "birth_date")
        rows = []
        for key in keys:
            if self.sees(key):
                rows.append((Person._meta.get_field(key).verbose_name, getattr(self.person, key)))
        return rows

    def contacts(self) -> list[dict[str, Any]]:
        return contact_sections(self.subject, self.person)

    def relationships(self) -> dict[str, Any] | None:
        if not self.sees("role", "relationships"):
            return None
        rows = self.person.relationships.select_related("organization", "role")
        sections = relationship_rows(self.subject, rows, show="organization")
        if can(self.subject, "people.add_relationship") and can(self.subject, "people.view_organization"):
            sections["add_url"] = reverse("open_ams_people:relationship_add", args=[self.person.pk])
        return sections

    def custom_fields(self) -> list[tuple[str, Any]]:
        rows = []
        for definition in definitions_for(Person):
            if custom_field_access(self.subject, definition) >= Access.VIEW and definition.key in self.person.custom:
                rows.append((definition.label, self.person.custom[definition.key]))
        return rows

    def history(self) -> list[dict[str, Any]]:
        former = PersonMerge.objects.filter(survivor=self.person).values_list("merged_pk", flat=True)
        return history_rows(self.subject, self.person, "people", former_pks=former)


def history_rows(subject: Subject, record: Any, source_key: str, former_pks: Any = ()) -> list[dict[str, Any]]:
    """The latest changes to a person or an organization record (and, for a person, to people merged into it). A
    changed field's values show only when the staff user may see that field; otherwise only its name."""
    events = list(events_for(record, former_pks=former_pks)[:HISTORY_ROWS])
    source = catalogue.source(source_key)
    user_ids = {e.pgh_context.get("user") for e in events if e.pgh_context and e.pgh_context.get("user")}
    users = {user.pk: user.display_name for user in get_user_model().objects.filter(pk__in=user_ids)}
    # API clients by name (not personal data, D-0099; #213). The api module sits above people, so by app label.
    client_ids = {e.pgh_context.get("api_client") for e in events if e.pgh_context and e.pgh_context.get("api_client")}
    clients = dict(apps.get_model("api", "ApiClient").objects.filter(pk__in=client_ids).values_list("pk", "name"))
    rows = []
    for event in events:
        changes = []
        for name, values in sorted((event.pgh_diff or {}).items()):
            if name in ("updated_at", "created_at"):
                continue
            shown = source.field(name) is not None and can_see(subject, source_key, name)
            label = _field_label(type(record), name)
            changes.append({"field": label, "old": values[0], "new": values[1], "shown": shown})
        context = event.pgh_context or {}
        user_id = context.get("user")
        rows.append(
            {
                "at": event.pgh_created_at,
                "label": event.pgh_label,
                "user": users.get(user_id) or _client_label(context.get("api_client"), clients),
                "changes": changes,
            }
        )
    return rows


def _client_label(client_id: Any, clients: dict[int, str]) -> str:
    if not client_id:
        return ""
    name = clients.get(client_id)
    return _("%(name)s (API client)") % {"name": name} if name else str(_("API client"))


def contact_sections(subject: Subject, owner: Person | Organization) -> list[dict[str, Any]]:
    """The owner's contact points by kind, with the links the staff user may follow to add, edit or remove one. The
    main field of the kind (email, number, first line) decides whether the section shows at all."""
    owner_key = "person" if isinstance(owner, Person) else "organization"
    sections = []
    for kind in people_forms.KINDS.values():
        if not can_see(subject, kind.key, kind.main):
            continue
        name = kind.model._meta.model_name
        whole = people_forms.can_add(subject, kind)
        may_add = whole and can(subject, f"people.add_{name}")
        may_edit = can(subject, f"people.change_{name}") and bool(people_forms.editable(subject, kind.key, kind.fields))
        may_remove = whole and can(subject, f"people.delete_{name}")
        rows = scoped(subject, kind.key, getattr(owner, kind.related).select_related("type"))
        sees = functools.partial(can_see, subject, kind.key)
        sections.append(
            {
                "key": kind.key,
                "label": kind.label,
                "add_label": kind.titles[0],
                "add_url": reverse("open_ams_people:contact_add", args=[owner_key, owner.pk, kind.key])
                if may_add
                else "",
                "rows": [
                    {
                        "text": kind.text(row, sees),
                        "type": row.type.label,
                        "preferred": row.is_preferred,
                        "edit_url": reverse("open_ams_people:contact", args=[kind.key, row.pk]) if may_edit else "",
                        "remove_url": reverse("open_ams_people:contact_remove", args=[kind.key, row.pk])
                        if may_remove
                        else "",
                    }
                    for row in rows
                ],
            }
        )
    return sections


def relationship_rows(subject: Subject, rows: Any, *, show: str) -> dict[str, Any]:
    """Current and past relationships, naming the other side (``show`` is "organization" or "person") as far as the
    staff user may see it, with a link to it and to end a current one."""
    today = datetime.datetime.now(zoneinfo.ZoneInfo(settings.ASSOCIATION_TIME_ZONE)).date()
    if show == "organization":
        name_shown = can_see(subject, "relationships", "organization.name")
        link_name = "open_ams_people:organization" if can(subject, "people.view_organization") else None
    else:
        name_shown = can_see(subject, "people", "name")
        link_name = "open_ams_people:member"
    may_end = can(subject, "people.change_relationship") and can_edit(subject, "relationships", "end_date")
    current, past = [], []
    for row in scoped(subject, "relationships", rows):
        other = getattr(row, show)
        ended = row.end_date is not None and row.end_date < today
        entry = {
            "role": row.role.label,
            show: (other.name if show == "organization" else other.display_name) if name_shown else "",
            "url": reverse(link_name, args=[other.pk]) if link_name and name_shown else "",
            "start_date": row.start_date,
            "end_date": row.end_date,
            "primary": row.is_primary,
            "end_url": reverse("open_ams_people:relationship_end", args=[row.pk])
            if may_end and row.end_date is None
            else "",
        }
        (past if ended else current).append(entry)
    return {"current": current, "past": past}


def _field_label(model: Any, name: str) -> str:
    try:
        return str(model._meta.get_field(name).verbose_name)
    except FieldDoesNotExist:
        return name
