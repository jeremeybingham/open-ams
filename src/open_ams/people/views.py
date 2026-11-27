# SPDX-License-Identifier: AGPL-3.0-or-later
"""Staff screens for people inside the Wagtail admin (D-0017, D-0120): the list of people and the member page.

Every field and row goes through the permission service (D-0106): rows through ``scoped``, columns and fields
through ``can_see``. A field the staff user may not see is not queried, shown or searched on. Opening a member page
leaves an access record (D-0100).
"""

import datetime
import zoneinfo
from typing import Any

import django_filters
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

from open_ams.core.custom import custom_field_access, definitions_for
from open_ams.history import events_for, record_access
from open_ams.people.models import (
    Address,
    DuplicatePair,
    EmailAddress,
    Person,
    PersonMerge,
    Phone,
    Relationship,
)
from open_ams.people.staff import OVERVIEW, member_panels
from open_ams.permissions import Access, Subject, can, can_see, scoped, staff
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
        sections = []
        for source, related, label, describe in (
            ("email_addresses", "email_addresses", _("Email addresses"), lambda row: row.email),
            ("phones", "phones", _("Phones"), _phone_text),
            ("addresses", "addresses", _("Addresses"), str),
        ):
            # The main field of the kind (email, number, first line) decides whether the section shows at all.
            main = {"email_addresses": "email", "phones": "number", "addresses": "line1"}[source]
            if not self.sees(main, source):
                continue
            rows = scoped(self.subject, source, getattr(self.person, related).select_related("type"))
            sections.append(
                {
                    "key": source,
                    "label": label,
                    "rows": [
                        {"text": describe(row), "type": row.type.label, "preferred": row.is_preferred} for row in rows
                    ],
                }
            )
        return sections

    def relationships(self) -> dict[str, Any] | None:
        if not self.sees("role", "relationships"):
            return None
        shows_organization = self.sees("organization.name", "relationships")
        rows = scoped(self.subject, "relationships", self.person.relationships.select_related("organization", "role"))
        today = datetime.datetime.now(zoneinfo.ZoneInfo(settings.ASSOCIATION_TIME_ZONE)).date()
        current, past = [], []
        for row in rows:
            entry = {
                "role": row.role.label,
                "organization": row.organization.name if shows_organization else "",
                "start_date": row.start_date,
                "end_date": row.end_date,
                "primary": row.is_primary,
            }
            (past if row.end_date and row.end_date < today else current).append(entry)
        return {"current": current, "past": past}

    def custom_fields(self) -> list[tuple[str, Any]]:
        rows = []
        for definition in definitions_for(Person):
            if custom_field_access(self.subject, definition) >= Access.VIEW and definition.key in self.person.custom:
                rows.append((definition.label, self.person.custom[definition.key]))
        return rows

    def history(self) -> list[dict[str, Any]]:
        """The latest changes to the person record (and to people merged into it). A changed field's values show
        only when the staff user may see that field; otherwise only its name."""
        former = PersonMerge.objects.filter(survivor=self.person).values_list("merged_pk", flat=True)
        events = list(events_for(self.person, former_pks=former)[:HISTORY_ROWS])
        source = catalogue.source("people")
        user_ids = {e.pgh_context.get("user") for e in events if e.pgh_context and e.pgh_context.get("user")}
        users = dict(get_user_model().objects.filter(pk__in=user_ids).values_list("pk", "username"))
        rows = []
        for event in events:
            changes = []
            for name, values in sorted((event.pgh_diff or {}).items()):
                if name in ("updated_at", "created_at"):
                    continue
                shown = source.field(name) is not None and self.sees(name)
                label = _field_label(name)
                changes.append({"field": label, "old": values[0], "new": values[1], "shown": shown})
            user_id = (event.pgh_context or {}).get("user")
            rows.append(
                {
                    "at": event.pgh_created_at,
                    "label": event.pgh_label,
                    "user": users.get(user_id) or "",
                    "changes": changes,
                }
            )
        return rows


def _phone_text(phone: Phone) -> str:
    return f"{phone.number} x{phone.extension}" if phone.extension else phone.number


def _field_label(name: str) -> str:
    try:
        return str(Person._meta.get_field(name).verbose_name)
    except FieldDoesNotExist:
        return name
