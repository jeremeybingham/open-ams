# SPDX-License-Identifier: AGPL-3.0-or-later
"""The portal's pages (D-0075, D-0142). Everyone signed in may open the portal; what they see is their own person
record (the ``own_*`` record scopes) through the field policy (D-0106). A login with no person record sees a page
that says so."""

import datetime
import zoneinfo
from typing import Any

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.utils.translation import gettext as _

from open_ams.people.models import Person, Relationship
from open_ams.permissions import Subject, can_see, member, scoped
from open_ams.portal import profile
from open_ams.portal.registry import pages, profile_sections


def _own(request: HttpRequest) -> tuple[Subject, Person | None]:
    subject = member(request.user)
    return subject, scoped(subject, "people", Person.objects.all()).first()


def _no_record(request: HttpRequest) -> HttpResponse:
    return render(request, "portal/no_record.html", {"page_title": _("No member record")})


@login_required
def home(request: HttpRequest) -> HttpResponse:
    _subject, person = _own(request)
    if person is None:
        return _no_record(request)
    others = [page for page in pages(request) if page.key != "home"]
    return render(request, "portal/home.html", {"page_title": _("Home"), "person": person, "pages": others})


@login_required
def profile_page(request: HttpRequest) -> HttpResponse:
    subject, person = _own(request)
    if person is None:
        return _no_record(request)

    def sees(key: str, source: str = "people") -> bool:
        return can_see(subject, source, key)

    details = [
        (Person._meta.get_field(key).verbose_name, getattr(person, key))
        for key in profile.visible(subject, "people", profile.DETAILS)
    ]
    custom = [
        (definition.label, person.custom[definition.key])
        for definition, _access in profile.custom_fields(subject)
        if definition.key in person.custom
    ]
    sections = []
    for kind in profile.KINDS.values():
        if not sees(kind.main, kind.key):
            continue
        editable = bool(profile.editable(subject, kind.key, kind.fields))
        removable = profile.can_add(subject, kind)
        rows = scoped(subject, kind.key, getattr(person, kind.related).select_related("type"))
        sections.append(
            {
                "kind": kind,
                "can_add": removable,
                "rows": [
                    {
                        "pk": row.pk,
                        "text": kind.text(row, lambda key, source=kind.key: sees(key, source)),
                        "type": row.type.label if sees("type", kind.key) else "",
                        "preferred": row.is_preferred and sees("is_preferred", kind.key),
                        "can_edit": editable,
                        "can_remove": removable,
                    }
                    for row in rows
                ],
            }
        )
    context = {
        "page_title": _("Profile"),
        "person": person,
        "details": details,
        "custom": custom,
        "can_edit_details": profile.details_form(subject, person) is not None,
        "sections": sections,
        "organizations": _organizations(subject, person),
        "extra_sections": [
            {"template": section.template, "context": found}
            for section in profile_sections()
            if (found := section.context(request, person)) is not None
        ],
    }
    return render(request, "portal/profile.html", context)


def _organizations(subject: Subject, person: Person) -> list[dict[str, Any]] | None:
    if not can_see(subject, "relationships", "role"):
        return None
    shows_name = can_see(subject, "relationships", "organization.name")
    today = datetime.datetime.now(zoneinfo.ZoneInfo(settings.ASSOCIATION_TIME_ZONE)).date()
    rows = scoped(
        subject, "relationships", Relationship.objects.filter(person=person).select_related("organization", "role")
    )
    return [
        {"role": row.role.label, "organization": row.organization.name if shows_name else ""}
        for row in rows
        if row.end_date is None or row.end_date >= today
    ]


@login_required
def edit_details(request: HttpRequest) -> HttpResponse:
    subject, person = _own(request)
    if person is None:
        return _no_record(request)
    form = profile.details_form(subject, person, request.POST if request.method == "POST" else None)
    if form is None:
        raise Http404
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            form.save()
        messages.success(request, _("Your profile was saved."))
        return redirect("portal:profile")
    return render(request, "portal/edit.html", {"page_title": _("Edit your details"), "form": form})


def _kind(key: str) -> profile.Kind:
    kind = profile.KINDS.get(key)
    if kind is None:
        raise Http404
    return kind


def _row(subject: Subject, person: Person, kind: profile.Kind, pk: int) -> Any:
    rows = scoped(subject, kind.key, getattr(person, kind.related).all())
    row = rows.filter(pk=pk).first()
    if row is None:
        raise Http404
    return row


@login_required
def edit_contact(request: HttpRequest, kind_key: str, pk: int | None = None) -> HttpResponse:
    subject, person = _own(request)
    if person is None:
        return _no_record(request)
    kind = _kind(kind_key)
    if pk is None:
        if not profile.can_add(subject, kind):
            raise Http404
        instance = kind.model(person=person)
        title = kind.titles[0]
    else:
        instance = _row(subject, person, kind, pk)
        title = kind.titles[1]
    form = profile.contact_form(subject, kind, instance, request.POST if request.method == "POST" else None)
    if form is None:
        raise Http404
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            row = form.save(commit=False)
            if row.is_preferred:
                # One preferred row per type (a unique index): the new preferred one takes over.
                others = kind.model.objects.filter(person=person, type=row.type, is_preferred=True)
                if row.pk:
                    others = others.exclude(pk=row.pk)
                for other in others:
                    other.is_preferred = False
                    other.save(update_fields=["is_preferred", "updated_at"])
            row.save()
        messages.success(request, _("Your profile was saved."))
        return redirect("portal:profile")
    return render(
        request,
        "portal/edit.html",
        {"page_title": title, "form": form},
    )


@login_required
def remove_contact(request: HttpRequest, kind_key: str, pk: int) -> HttpResponse:
    subject, person = _own(request)
    if person is None:
        return _no_record(request)
    kind = _kind(kind_key)
    if not profile.can_add(subject, kind):
        raise Http404
    row = _row(subject, person, kind, pk)
    if request.method == "POST":
        row.delete()
        messages.success(request, _("Removed from your profile."))
        return redirect("portal:profile")
    context = {
        "page_title": kind.titles[2],
        "text": kind.text(row, lambda key: can_see(subject, kind.key, key)),
    }
    return render(request, "portal/remove.html", context)
