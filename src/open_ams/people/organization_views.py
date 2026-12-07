# SPDX-License-Identifier: AGPL-3.0-or-later
"""Staff screens for organizations (#181): the list and the organization page with its details, contact points,
parent and branches, people (current and past relationships, D-0027), custom fields and change history.

Rows go through ``scoped`` and fields through ``can_see`` (D-0106), as on the people screens.
"""

from typing import Any

from django.core.exceptions import PermissionDenied
from django.db.models import Count, F, Q
from django.http import Http404, HttpRequest, HttpResponse
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from django.views.generic import TemplateView
from wagtail.admin.ui.tables import Column, TitleColumn
from wagtail.admin.views.generic.base import BaseListingView, WagtailAdminTemplateMixin
from wagtail.admin.widgets.button import HeaderButton

from open_ams.core.custom import custom_field_access, definitions_for
from open_ams.history import record_access
from open_ams.people import forms as people_forms
from open_ams.people.models import Organization, Person
from open_ams.people.staff import organization_panels
from open_ams.people.views import contact_sections, history_rows, relationship_rows
from open_ams.permissions import Access, Subject, can, can_see, scoped, staff

VIEW = "people.view_organization"


def _subject(request: HttpRequest) -> Subject:
    subject = staff(request.user)
    if not can(subject, VIEW):
        raise PermissionDenied
    return subject


def _home() -> list[dict[str, Any]]:
    return [{"url": reverse("wagtailadmin_home"), "label": _("Home")}]


class OrganizationListView(BaseListingView):
    """Every organization the staff user may see: search by name, sort by name or kind."""

    page_title = _("Organizations")
    header_icon = "group"
    paginate_by = 50
    is_searchable = True
    default_ordering = "name"
    index_url_name = "open_ams_people:organizations"
    index_results_url_name = "open_ams_people:organizations_results"
    verbose_name = _("organization")
    verbose_name_plural = _("organizations")

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        self.subject = _subject(request)
        return super().dispatch(request, *args, **kwargs)

    @property
    def breadcrumbs_items(self) -> list[dict[str, Any]]:
        return _home()

    @property
    def header_buttons(self) -> list[HeaderButton]:
        if not can(self.subject, "people.add_organization"):
            return []
        return [HeaderButton(_("Add an organization"), reverse("open_ams_people:organization_add"), icon_name="plus")]

    @property
    def columns(self) -> list[Column]:
        columns = []
        if can_see(self.subject, "organizations", "name"):
            columns.append(
                TitleColumn(
                    "name",
                    label=_("Name"),
                    sort_key="name",
                    get_url=lambda row: reverse("open_ams_people:organization", args=[row.pk]),
                )
            )
        if can_see(self.subject, "organizations", "kind"):
            columns.append(Column("kind_label", label=_("Kind"), accessor="get_kind_display", sort_key="kind"))
        if can_see(self.subject, "organizations", "parent.name"):
            columns.append(Column("parent_name", label=_("Part of"), accessor="parent_name"))
        if can_see(self.subject, "relationships", "role"):
            columns.append(Column("people", label=_("Current people"), accessor="people"))
        return columns

    def get_base_queryset(self) -> Any:
        rows = scoped(self.subject, "organizations", Organization.objects.all())
        current = Q(relationships__end_date__isnull=True)
        return rows.annotate(people=Count("relationships", filter=current), parent_name=F("parent__name"))

    def order_queryset(self, queryset: Any) -> Any:
        if not self.ordering:
            return queryset
        sign = "-" if self.ordering.startswith("-") else ""
        return queryset.order_by(self.ordering, f"{sign}pk")

    def search_queryset(self, queryset: Any) -> Any:
        text = self.search_query.strip()
        if not text or not can_see(self.subject, "organizations", "name"):
            return queryset
        return queryset.filter(name__icontains=text)


class OrganizationPageView(WagtailAdminTemplateMixin, TemplateView):
    template_name = "people/staff/organization_page.html"
    header_icon = "group"

    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        self.subject = _subject(request)
        rows = scoped(self.subject, "organizations", Organization.objects.select_related("parent"))
        self.organization = rows.filter(pk=kwargs["pk"]).first()
        if self.organization is None:
            raise Http404
        record_access(request.user, "view", obj=self.organization)
        return super().get(request, *args, **kwargs)

    def sees(self, path: str, source: str = "organizations") -> bool:
        return can_see(self.subject, source, path)

    def get_page_title(self) -> str:
        return self.organization.name if self.sees("name") else _("Organization")

    def get_breadcrumbs_items(self) -> list[dict[str, Any]]:
        return [
            *_home(),
            {"url": reverse("open_ams_people:organizations"), "label": _("Organizations")},
            {"url": "", "label": self.get_page_title()},
        ]

    @property
    def header_buttons(self) -> list[HeaderButton]:
        organization = self.organization
        if not can(self.subject, "people.change_organization"):
            return []
        if people_forms.details_form(self.subject, organization) is None:
            return []
        url = reverse("open_ams_people:organization_edit", args=[organization.pk])
        return [HeaderButton(_("Edit details"), url, icon_name="edit")]

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        organization = self.organization
        context.update(
            organization=organization,
            details=self.details(),
            contacts=contact_sections(self.subject, organization),
            branches=self.branches(),
            relationships=self.people(),
            custom=self.custom_fields(),
            history=history_rows(self.subject, organization, "organizations"),
            panels=self.panels(),
        )
        return context

    def panels(self) -> list[dict[str, Any]]:
        """Panels other modules registered (``people.staff.register_organization_panel``), such as memberships."""
        found = []
        for panel in organization_panels():
            panel_context = panel.context(self.request, self.organization)
            if panel_context is not None:
                found.append({"panel": panel, "context": panel_context})
        return found

    def details(self) -> list[tuple[str, Any, str]]:
        """(label, value, link) rows."""
        organization, rows = self.organization, []
        if self.sees("kind"):
            rows.append((_("Kind"), organization.get_kind_display(), ""))
        if self.sees("parent.name") and organization.parent_id:
            parent = organization.parent
            visible = scoped(self.subject, "organizations", Organization.objects.filter(pk=parent.pk)).exists()
            url = reverse("open_ams_people:organization", args=[parent.pk]) if visible else ""
            rows.append((_("Part of"), parent.name, url))
        if self.sees("website") and organization.website:
            rows.append((_("Website"), organization.website, organization.website))
        return rows

    def branches(self) -> list[dict[str, Any]] | None:
        if not self.sees("children.name"):
            return None
        rows = scoped(self.subject, "organizations", self.organization.children.order_by("name"))
        return [{"name": row.name, "url": reverse("open_ams_people:organization", args=[row.pk])} for row in rows]

    def people(self) -> dict[str, Any] | None:
        if not can_see(self.subject, "relationships", "role") or not can(self.subject, "people.view_person"):
            return None
        people = scoped(self.subject, "people", Person.objects.all())
        rows = (
            self.organization.relationships.filter(person__in=people)
            .select_related("person", "role")
            .order_by("person__family_name", "person__given_name", "pk")
        )
        sections = relationship_rows(self.subject, rows, show="person")
        if can(self.subject, "people.add_relationship"):
            sections["add_url"] = reverse("open_ams_people:organization_person_search", args=[self.organization.pk])
        return sections

    def custom_fields(self) -> list[tuple[str, Any]]:
        rows = []
        for definition in definitions_for(Organization):
            if custom_field_access(self.subject, definition) < Access.VIEW:
                continue
            if definition.key in self.organization.custom:
                rows.append((definition.label, self.organization.custom[definition.key]))
        return rows
