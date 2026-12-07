# SPDX-License-Identifier: AGPL-3.0-or-later
"""The one staff search box (#187, D-0020, D-0205): what the search in the admin sidebar looks through.

A module or layer registers a provider in its ``AppConfig.ready``::

    from open_ams.staffwork.search import Provider, Result, register_provider

    def _by_nrds_id(subject, text):
        ...
        return [Result(title="Pat Example", detail="NRDS ID 123456789", url=reverse(...))]

    register_provider(Provider("nrds_id", _("NRDS ID"), "people.view_person", _by_nrds_id))

A provider's function gets the staff subject and the text typed (at least ``MIN_LENGTH`` characters, whitespace
trimmed) and returns up to ``LIMIT`` results through the permission service: rows through ``scoped``, fields only when
``can_see``. A provider the staff user holds no permission for is skipped. Here: people (name, member number, email
address, phone), organizations (name) and groups (name); the people name search uses the trigram index (D-0020).
"""

import re
from collections.abc import Callable
from dataclasses import dataclass

from django.db.models import CharField, F, Func, Q, Value
from django.db.models.functions import Lower
from django.urls import reverse
from django.utils.functional import Promise
from django.utils.translation import gettext_lazy as _

from open_ams.permissions import Subject, can, can_see, scoped

MIN_LENGTH = 2
LIMIT = 25


@dataclass(frozen=True)
class Result:
    title: str
    url: str
    detail: str = ""
    exact: bool = False  # an exact match on an identifier (member number, email address): it goes first


@dataclass(frozen=True)
class Provider:
    key: str
    label: str | Promise
    permission: str
    search: Callable[[Subject, str], list[Result]]
    order: int = 100


_providers: dict[str, Provider] = {}


def register_provider(*new: Provider) -> None:
    for p in new:
        if p.key in _providers:
            raise ValueError(f"search provider {p.key!r} is registered twice")
        _providers[p.key] = p


def providers() -> list[Provider]:
    return sorted(_providers.values(), key=lambda p: (p.order, p.key))


def usable(subject: Subject) -> bool:
    return any(can(subject, p.permission) for p in providers())


def find(subject: Subject, text: str) -> list[tuple[Provider, list[Result]]]:
    """The results of every provider the subject may use, exact matches first; providers with none are left out."""
    text = " ".join(text.split())
    if len(text) < MIN_LENGTH:
        return []
    found = []
    for provider in providers():
        if not can(subject, provider.permission):
            continue
        results = sorted(provider.search(subject, text)[:LIMIT], key=lambda r: not r.exact)
        if results:
            found.append((provider, results))
    return found


# --- people and organizations ---

_NAME_LC = Func(
    F("given_name"),
    Value(" "),
    F("family_name"),
    template="lower(%(expressions)s)",
    arg_joiner=" || ",
    output_field=CharField(),
)  # the expression of the trigram index people_person_name_trgm (people migration 0003)
_DIGITS = Func(F("number"), Value(r"\D"), Value(""), Value("g"), function="regexp_replace", output_field=CharField())


def _people(subject: Subject, text: str) -> list[Result]:
    from open_ams.people.models import EmailAddress, Person, Phone

    lowered = text.lower()
    condition = Q(pk__in=[])
    queryset = scoped(subject, "people", Person.objects.all())
    if can_see(subject, "people", "name"):
        queryset = queryset.annotate(name_lc=_NAME_LC)
        words = Q()
        for word in lowered.split():
            words &= Q(name_lc__contains=word) | Q(preferred_name__icontains=word)
        condition |= words
    if can_see(subject, "people", "member_number"):
        condition |= Q(member_number__iexact=text)
    if can_see(subject, "people", "email_addresses.email"):
        emails = scoped(subject, "email_addresses", EmailAddress.objects.all())
        matching = emails.annotate(lc=Lower("email")).filter(lc__contains=lowered, person__isnull=False)
        condition |= Q(pk__in=matching.values("person"))
    digits = re.sub(r"\D", "", text)
    if len(digits) >= 4 and not re.search(r"[^\d\s()+.\-x]", lowered) and can_see(subject, "people", "phones.number"):
        phones = scoped(subject, "phones", Phone.objects.all()).annotate(digits=_DIGITS)
        condition |= Q(pk__in=phones.filter(digits__contains=digits, person__isnull=False).values("person"))
    sees_name = can_see(subject, "people", "name")
    sees_number = can_see(subject, "people", "member_number")
    results = []
    for person in queryset.filter(condition).order_by("family_name", "given_name", "pk")[:LIMIT]:
        number = person.member_number if sees_number else None
        results.append(
            Result(
                title=person.display_name if sees_name else str(_("Person")),
                url=reverse("open_ams_people:member", args=[person.pk]),
                detail=str(_("Member %(number)s") % {"number": number}) if number else "",
                exact=bool(number) and number.lower() == lowered,
            )
        )
    return results


def _organizations(subject: Subject, text: str) -> list[Result]:
    from open_ams.people.models import Organization

    if not can_see(subject, "organizations", "name"):
        return []
    condition = Q()
    for word in text.split():
        condition &= Q(name__icontains=word)
    rows = scoped(subject, "organizations", Organization.objects.filter(condition)).order_by("name", "pk")[:LIMIT]
    return [
        Result(
            title=org.name,
            url=reverse("open_ams_people:organization", args=[org.pk]),
            detail=str(org.get_kind_display()) if can_see(subject, "organizations", "kind") else "",
            exact=org.name.lower() == text.lower(),
        )
        for org in rows
    ]


def _groups(subject: Subject, text: str) -> list[Result]:
    from open_ams.groups.models import Group

    if not can_see(subject, "groups", "name"):
        return []
    condition = Q()
    for word in text.split():
        condition &= Q(name__icontains=word)
    rows = scoped(subject, "groups", Group.objects.filter(condition).select_related("type")).order_by("name", "pk")
    sees_type = can_see(subject, "groups", "type")
    return [
        Result(
            title=group.name,
            url=reverse("open_ams_groups:group", args=[group.pk]),
            detail=group.type.label if sees_type else "",
            exact=group.name.lower() == text.lower(),
        )
        for group in rows[:LIMIT]
    ]


def register_core() -> None:
    register_provider(
        Provider("people", _("People"), "people.view_person", _people, order=10),
        Provider("organizations", _("Organizations"), "people.view_organization", _organizations, order=20),
        Provider("groups", _("Groups"), "groups.view_group", _groups, order=30),
    )
