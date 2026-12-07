# SPDX-License-Identifier: AGPL-3.0-or-later
"""Staff screens for possible duplicates and merging two people (#185, D-0030, D-0135, D-0163).

- **Duplicates:** the open pairs the matching rules found, oldest first, through the record scopes.
- **Compare and merge:** two people side by side (the fields staff may see, and how many rows of each kind would
  move); staff choose which person survives and, for each field that differs, whose value it keeps, then confirm. Or
  mark the pair "not a duplicate". The merge itself is ``open_ams.people.merge.merge_people``, which checks the merge
  permission again; a refusal it raises (two logins, overlapping terms) is shown on the page.
- **Merge with...:** from the member page, search for the other person and open the same compare screen.

Every person shown goes through ``scoped`` and every field through ``can_see`` (D-0106). A pair is compared only if
the staff user may see both people, whether or not a flagged pair exists for them.
"""

from typing import Any

from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Q
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from django.views.generic import TemplateView
from wagtail.admin.views.generic.base import WagtailAdminTemplateMixin

from open_ams.core.custom import custom_field_access, definitions_for
from open_ams.history import record_access
from open_ams.people import duplicates, merge
from open_ams.people.attention import _reasons
from open_ams.people.models import ContactPoint, DuplicatePair, Person
from open_ams.people.staff_edit import record_name, require
from open_ams.people.views import _home
from open_ams.permissions import Access, Subject, can, can_see, scoped

LIST_ROWS = 200
SEARCH_ROWS = 20


def _people(subject: Subject):
    return scoped(subject, "people", Person.objects.all())


def _person(subject: Subject, pk: int) -> Person:
    person = _people(subject).filter(pk=pk).first()
    if person is None:
        raise Http404
    return person


class _Base(WagtailAdminTemplateMixin, TemplateView):
    header_icon = "group"
    subject: Subject

    def get_breadcrumbs_items(self) -> list[dict[str, Any]]:
        return [*_home(), {"url": reverse("open_ams_people:list"), "label": _("People")}, *self.trail()]

    def trail(self) -> list[dict[str, Any]]:
        return [{"url": "", "label": self.get_page_title()}]


class DuplicateListView(_Base):
    """Open duplicate pairs, oldest first."""

    template_name = "people/staff/duplicates.html"
    page_title = _("Possible duplicates")

    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        self.subject = require(request, "people.view_person", "people.view_duplicatepair")
        return super().get(request, *args, **kwargs)

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        open_pairs = DuplicatePair.objects.filter(status=DuplicatePair.Status.OPEN)
        pairs = scoped(self.subject, "duplicate_pairs", open_pairs).select_related("person_a", "person_b")
        visible = _people(self.subject)
        ids = set(visible.filter(pk__in=pairs.values("person_a")).values_list("pk", flat=True))
        ids |= set(visible.filter(pk__in=pairs.values("person_b")).values_list("pk", flat=True))
        rows, total = [], 0
        for pair in pairs.order_by("found_at", "pk"):
            if pair.person_a_id not in ids or pair.person_b_id not in ids:
                continue  # a pair is shown only when both people are
            total += 1
            if len(rows) < LIST_ROWS:
                rows.append(
                    {
                        "a": record_name(self.subject, pair.person_a),
                        "b": record_name(self.subject, pair.person_b),
                        "reasons": _reasons(pair),
                        "found": pair.found_at,
                        "url": compare_url(pair.person_a_id, pair.person_b_id),
                    }
                )
        context.update(rows=rows, total=total, limit=LIST_ROWS, may_merge=can(self.subject, merge.PERMISSION))
        return context


def compare_url(a: int, b: int) -> str:
    return reverse("open_ams_people:merge", args=[min(a, b), max(a, b)])


class MergeWithView(_Base):
    """Search for the person to merge with, from the member page."""

    template_name = "people/staff/merge_with.html"
    page_title = _("Merge with…")

    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        self.subject = require(request, "people.view_person", merge.PERMISSION)
        self.person = _person(self.subject, kwargs["pk"])
        return super().get(request, *args, **kwargs)

    def trail(self) -> list[dict[str, Any]]:
        url = reverse("open_ams_people:member", args=[self.person.pk])
        return [{"url": url, "label": record_name(self.subject, self.person)}, *super().trail()]

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        text = self.request.GET.get("q", "").strip()
        found = []
        if text:
            query = Q(member_number=text)
            if can_see(self.subject, "people", "name"):
                query |= Q(given_name__icontains=text) | Q(family_name__icontains=text)
            for other in (
                _people(self.subject)
                .filter(query)
                .exclude(pk=self.person.pk)
                .order_by("family_name", "pk")[:SEARCH_ROWS]
            ):
                found.append(
                    {
                        "name": record_name(self.subject, other),
                        "number": other.member_number if can_see(self.subject, "people", "member_number") else None,
                        "url": compare_url(self.person.pk, other.pk),
                    }
                )
        context.update(
            person=self.person,
            q=text,
            found=found,
            name=record_name(self.subject, self.person),
            limit=SEARCH_ROWS,
            back=reverse("open_ams_people:member", args=[self.person.pk]),
        )
        return context


class MergeView(_Base):
    """Compare two people and merge them (or mark the pair as not duplicates)."""

    template_name = "people/staff/merge.html"
    page_title = _("Compare and merge")

    def prepare(self, request: HttpRequest, **kwargs: Any) -> None:
        self.subject = require(request, "people.view_person", merge.PERMISSION)
        if kwargs["a"] == kwargs["b"]:
            raise Http404
        self.a, self.b = _person(self.subject, kwargs["a"]), _person(self.subject, kwargs["b"])
        pair = DuplicatePair.objects.filter(person_a=min(self.a.pk, self.b.pk), person_b=max(self.a.pk, self.b.pk))
        self.pair = (
            scoped(self.subject, "duplicate_pairs", pair).first()
            if can(self.subject, "people.view_duplicatepair")
            else None
        )
        self.error = ""

    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        self.prepare(request, **kwargs)
        for person in (self.a, self.b):
            record_access(request.user, "view", obj=person)
        return super().get(request, *args, **kwargs)

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        self.prepare(request, **kwargs)
        if "dismiss" in request.POST:
            return self.dismiss(request)
        return self.merge(request) or self.render_to_response(self.get_context_data(**kwargs))

    def dismiss(self, request: HttpRequest) -> HttpResponse:
        if self.pair is None or self.pair.status != DuplicatePair.Status.OPEN:
            raise Http404
        if not can(self.subject, "people.change_duplicatepair"):
            raise PermissionDenied
        duplicates.dismiss_pair(self.pair, by=self.subject)
        messages.success(request, _("Marked as not duplicates; the rules will not flag them again."))
        return redirect("open_ams_people:duplicates")

    def merge(self, request: HttpRequest) -> HttpResponse | None:
        data = request.POST
        both = {"a": self.a, "b": self.b}
        survivor_key = data.get("survivor")
        if survivor_key not in both:
            self.error = str(_("Choose which record to keep."))
            return None
        survivor, merged = both[survivor_key], both["b" if survivor_key == "a" else "a"]
        take = [
            row["key"]
            for row in self.rows()
            if row["differs"] and data.get(f"field.{row['key']}") not in (None, survivor_key)
        ]
        # A field is taken from the merged person when the choice names them; the service ignores an empty value.
        try:
            result = merge.merge_people(survivor, merged, by=self.subject, take=take)
        except ValidationError as error:
            self.error = " ".join(error.messages)
            return None
        messages.success(request, _("Merged. Everything that belonged to the other record now belongs to this one."))
        return redirect("open_ams_people:member", result.survivor_id)

    # What is compared: (key, label, value of each person), for the fields the staff user may see.
    def rows(self) -> list[dict[str, Any]]:
        rows = []
        for name in merge.CHOOSABLE:
            if not can_see(self.subject, "people", name):
                continue
            rows.append(
                self._row(name, Person._meta.get_field(name).verbose_name, getattr(self.a, name), getattr(self.b, name))
            )
        for definition in definitions_for(Person):
            if custom_field_access(self.subject, definition) >= Access.VIEW:
                key = definition.key
                rows.append(
                    self._row(f"custom.{key}", definition.label, self.a.custom.get(key), self.b.custom.get(key))
                )
        return [row for row in rows if row["a"] not in (None, "") or row["b"] not in (None, "")]

    @staticmethod
    def _row(key: str, label: Any, a: Any, b: Any) -> dict[str, Any]:
        both = a not in (None, "") and b not in (None, "")
        return {"key": key, "label": label, "a": a, "b": b, "differs": both and a != b}

    def counts(self) -> list[dict[str, Any]]:
        """How many rows of each kind belong to each person, for the kinds the staff user may view. They all move,
        except contact points the record kept already has; ``dropped`` says how many of those there are."""
        result = []
        for rel in merge._links():
            model, field = rel.related_model, rel.field.name
            if not can(self.subject, f"{model._meta.app_label}.view_{model._meta.model_name}"):
                continue
            a, b = (model.objects.filter(**{field: p}).count() for p in (self.a, self.b))
            if a or b:
                row = {"label": model._meta.verbose_name_plural, "a": a, "b": b, "dropped": ""}
                if model in merge.CONTACT_MODELS and field == "person":
                    row["dropped"] = self._dropped(model)
                result.append(row)
        return sorted(result, key=lambda row: str(row["label"]))

    def _dropped(self, model: type[ContactPoint]) -> str:
        """The repeats a merge would drop, which can depend on the record kept when one lists a value twice."""
        keep_a = len(merge.repeated_contact_points(model, self.a, self.b))
        keep_b = len(merge.repeated_contact_points(model, self.b, self.a))
        if keep_a != keep_b:
            return _("%(a)d if you keep the first record, %(b)d if the second") % {"a": keep_a, "b": keep_b}
        return str(keep_a) if keep_a else ""

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        posted = self.request.POST
        keep = posted.get("survivor") or ("a" if self.a.member_number or not self.b.member_number else "b")
        context.update(
            a=self.a,
            b=self.b,
            name_a=record_name(self.subject, self.a),
            name_b=record_name(self.subject, self.b),
            rows=self.rows(),
            counts=self.counts(),
            pair=self.pair if self.pair is not None and self.pair.status == DuplicatePair.Status.OPEN else None,
            reasons=_reasons(self.pair) if self.pair is not None else "",
            error=self.error,
            keep=keep,
            may_dismiss=can(self.subject, "people.change_duplicatepair"),
            back=reverse("open_ams_people:duplicates"),
        )
        return context

    def trail(self) -> list[dict[str, Any]]:
        return [{"url": reverse("open_ams_people:duplicates"), "label": _("Possible duplicates")}, *super().trail()]
