# SPDX-License-Identifier: AGPL-3.0-or-later
"""Staff screens for groups (#186): the list (by type, active or ended) and the group page with its roster as of a
date, its other terms and its subgroups.

Rows go through ``scoped`` and fields through ``can_see`` (D-0106), as on the people screens. Who may add or change is
shown as buttons; the edit service checks again (``open_ams.groups.edit``).
"""

import datetime
from typing import Any

import django_filters
from django.core.exceptions import PermissionDenied
from django.db.models import Count, F, Q
from django.http import Http404, HttpRequest, HttpResponse
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from django.views.generic import TemplateView
from wagtail.admin.filters import WagtailFilterSet
from wagtail.admin.ui.tables import Column, TitleColumn
from wagtail.admin.views.generic.base import BaseListingView, WagtailAdminTemplateMixin
from wagtail.admin.widgets.button import HeaderButton

from open_ams.groups.models import Group, GroupMembership, GroupType, association_today
from open_ams.history import record_access
from open_ams.permissions import Subject, can, can_see, scoped, staff

VIEW = "groups.view_group"


def _subject(request: HttpRequest) -> Subject:
    subject = staff(request.user)
    if not can(subject, VIEW):
        raise PermissionDenied
    return subject


def _home() -> list[dict[str, Any]]:
    return [{"url": reverse("wagtailadmin_home"), "label": _("Home")}]


def _active(on: datetime.date, prefix: str = "") -> Q:
    """The rows (a group, or a term under ``prefix``) in force on ``on``."""
    start, end = f"{prefix}start_date", f"{prefix}end_date"
    return (Q(**{f"{start}__isnull": True}) | Q(**{f"{start}__lte": on})) & (
        Q(**{f"{end}__isnull": True}) | Q(**{f"{end}__gte": on})
    )


class GroupFilterSet(WagtailFilterSet):
    type = django_filters.ModelChoiceFilter(
        queryset=GroupType.objects.all(), label=_("Type"), empty_label=_("Every type")
    )
    state = django_filters.ChoiceFilter(
        label=_("State"),
        empty_label=_("Active and ended"),
        choices=(("active", _("Active")), ("ended", _("Ended"))),
        method="filter_state",
    )

    class Meta:
        model = Group
        fields: tuple[str, ...] = ()

    def filter_state(self, queryset: Any, name: str, value: str) -> Any:
        ended = Q(end_date__lt=association_today())
        if value == "active":
            return queryset.exclude(ended)
        if value == "ended":
            return queryset.filter(ended)
        return queryset


class GroupListView(BaseListingView):
    """Every group the staff user may see: search by name, filter by type and state, sort."""

    page_title = _("Groups")
    header_icon = "group"
    paginate_by = 50
    is_searchable = True
    default_ordering = "name"
    index_url_name = "open_ams_groups:list"
    index_results_url_name = "open_ams_groups:list_results"
    filterset_class = GroupFilterSet
    verbose_name = _("group")
    verbose_name_plural = _("groups")

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        self.subject = _subject(request)
        return super().dispatch(request, *args, **kwargs)

    @property
    def breadcrumbs_items(self) -> list[dict[str, Any]]:
        return _home()

    @property
    def header_buttons(self) -> list[HeaderButton]:
        if not can(self.subject, "groups.add_group"):
            return []
        return [HeaderButton(_("Add a group"), reverse("open_ams_groups:add"), icon_name="plus")]

    @property
    def columns(self) -> list[Column]:
        subject = self.subject
        columns: list[Column] = []
        if can_see(subject, "groups", "name"):
            columns.append(
                TitleColumn(
                    "name",
                    label=_("Name"),
                    sort_key="name",
                    get_url=lambda row: reverse("open_ams_groups:group", args=[row.pk]),
                )
            )
        if can_see(subject, "groups", "type"):
            columns.append(Column("type_label", label=_("Type"), accessor="type_label", sort_key="type_label"))
        if can_see(subject, "groups", "parent.name"):
            columns.append(Column("parent_name", label=_("Part of"), accessor="parent_name"))
        if can_see(subject, "group_memberships", "position"):
            columns.append(Column("people", label=_("People now"), accessor="people", sort_key="people"))
        if can_see(subject, "groups", "start_date"):
            columns.append(Column("start_date", label=_("Started"), sort_key="start_date"))
        if can_see(subject, "groups", "end_date"):
            columns.append(Column("end_date", label=_("Ended"), sort_key="end_date"))
        return columns

    def get_base_queryset(self) -> Any:
        today = association_today()
        rows = scoped(self.subject, "groups", Group.objects.all())
        # Distinct people, not terms: someone who is both member and secretary counts once.
        people = Count("memberships__person", filter=_active(today, "memberships__"), distinct=True)
        return rows.annotate(type_label=F("type__label"), parent_name=F("parent__name"), people=people)

    def order_queryset(self, queryset: Any) -> Any:
        if not self.ordering:
            return queryset
        sign = "-" if self.ordering.startswith("-") else ""
        return queryset.order_by(self.ordering, f"{sign}pk")

    def search_queryset(self, queryset: Any) -> Any:
        text = self.search_query.strip()
        if not text or not can_see(self.subject, "groups", "name"):
            return queryset
        return queryset.filter(name__icontains=text)


class GroupPageView(WagtailAdminTemplateMixin, TemplateView):
    """One group: its details, the roster on a date (today unless ``?on=`` says otherwise), the terms not in force on
    that date, and its subgroups."""

    template_name = "groups/staff/group_page.html"
    header_icon = "group"

    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        self.subject = _subject(request)
        rows = scoped(self.subject, "groups", Group.objects.select_related("type", "parent"))
        self.group = rows.filter(pk=kwargs["pk"]).first()
        if self.group is None:
            raise Http404
        self.on = self.roster_date()
        record_access(request.user, "view", obj=self.group)
        return super().get(request, *args, **kwargs)

    def roster_date(self) -> datetime.date:
        try:
            return datetime.date.fromisoformat(self.request.GET.get("on", ""))
        except ValueError:
            return association_today()

    def sees(self, path: str, source: str = "groups") -> bool:
        return can_see(self.subject, source, path)

    def get_page_title(self) -> str:
        return self.group.name if self.sees("name") else _("Group")

    def get_breadcrumbs_items(self) -> list[dict[str, Any]]:
        return [
            *_home(),
            {"url": reverse("open_ams_groups:list"), "label": _("Groups")},
            {"url": "", "label": self.get_page_title()},
        ]

    @property
    def header_buttons(self) -> list[HeaderButton]:
        buttons = []
        if can(self.subject, "groups.change_group"):
            url = reverse("open_ams_groups:edit", args=[self.group.pk])
            buttons.append(HeaderButton(_("Edit details"), url, icon_name="edit"))
        if can(self.subject, "groups.add_groupmembership"):
            url = reverse("open_ams_groups:member_search", args=[self.group.pk])
            buttons.append(HeaderButton(_("Add a person"), url, icon_name="user", priority=1001))
        return buttons

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        group, subject = self.group, self.subject
        show_terms = self.sees("position", "group_memberships")
        terms = scoped(subject, "group_memberships", GroupMembership.objects.filter(group=group))
        terms = terms.select_related("person", "position").order_by("position__order", "person__family_name", "pk")
        in_force = list(terms.current(self.on)) if show_terms else []
        others = (
            list(terms.exclude(pk__in=[t.pk for t in in_force]).order_by("-start_date", "pk")) if show_terms else []
        )
        holding: dict[int, int] = {}
        for term in in_force:
            holding[term.person_id] = holding.get(term.person_id, 0) + 1
        change = can(subject, "groups.change_groupmembership")
        link_people = can(subject, "people.view_person")
        names = self.sees("person.name", "group_memberships")

        def open_ended(term: GroupMembership) -> bool:
            return term.end_date is None or term.end_date > self.on

        def row(term: GroupMembership) -> dict[str, Any]:
            return {
                "term": term,
                "name": term.person.display_name if names else _("Person"),
                "url": reverse("open_ams_people:member", args=[term.person_id]) if names and link_people else "",
                "edit_url": reverse("open_ams_groups:term_edit", args=[term.pk]) if change else "",
                "end_url": reverse("open_ams_groups:term_end", args=[term.pk]) if change and open_ended(term) else "",
                "leave_url": reverse("open_ams_groups:leave", args=[group.pk, term.person_id])
                if change and holding.get(term.person_id, 0) > 1
                else "",
            }

        subgroups = scoped(subject, "groups", Group.objects.filter(parent=group)).order_by("name", "pk")
        context.update(
            group=group,
            details=self.details(),
            on=self.on,
            is_today=self.on == association_today(),
            show_terms=show_terms,
            roster=[row(term) for term in in_force],
            others=[row(term) for term in others],
            subgroups=subgroups if self.sees("name") else [],
        )
        return context

    def details(self) -> list[tuple[Any, Any]]:
        group = self.group
        shown = (
            ("type", _("Type"), group.type.label),
            ("parent.name", _("Part of"), group.parent.name if group.parent else ""),
            ("description", _("Description"), group.description),
            ("visibility", _("Visibility"), group.get_visibility_display()),
            ("start_date", _("Started"), group.start_date),
            ("end_date", _("Ended"), group.end_date),
        )
        return [(label, value) for path, label, value in shown if self.sees(path)]
