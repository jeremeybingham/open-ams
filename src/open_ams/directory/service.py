# SPDX-License-Identifier: AGPL-3.0-or-later
"""Reading the directory (D-0193): the fields it offers and shows, the people listed, searching them, their values.

Everything is read as the directory reader, so the field policy and its scopes decide what may show; the setting
narrows it to the fields staff chose, and to the public ones for readers who are not members.
"""

from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass

from django.db.models import Q, QuerySet
from django.utils.functional import Promise
from django.utils.translation import gettext_lazy as _

from open_ams.directory import registry
from open_ams.directory.models import DirectorySettings, OptOut
from open_ams.permissions import can_see, directory_reader, scoped
from open_ams.reporting import catalogue

SOURCE = "people"

# The fields staff may choose from, in this order, with the label the directory shows. A field the field policy
# keeps from the directory reader is left out.
OFFERED: dict[str, str | Promise] = {
    "name": _("Name"),
    "prefix": _("Prefix"),
    "given_name": _("Given name"),
    "family_name": _("Family name"),
    "suffix": _("Suffix"),
    "preferred_name": _("Preferred name"),
    "relationships.organization.name": _("Organization"),
    "relationships.role": _("Role"),
    "memberships.type": _("Membership type"),
    "email_addresses.email": _("Email"),
    "phones.number": _("Phone"),
    "phones.extension": _("Phone extension"),
    "addresses.locality": _("City or town"),
    "addresses.region": _("State or region"),
    "addresses.postal_code": _("Postal code"),
    "addresses.country": _("Country"),
}
PER_PAGE = 25
_ORGANIZATION = "relationships.organization.name"


@dataclass(frozen=True)
class Column:
    path: str
    label: str | Promise


def settings() -> DirectorySettings:
    return DirectorySettings.load()


def offered() -> list[Column]:
    reader = directory_reader()
    return [Column(path, label) for path, label in OFFERED.items() if can_see(reader, SOURCE, path)]


def columns(*, public: bool, config: DirectorySettings | None = None) -> list[Column]:
    """The fields the directory shows, in the offered order: the public ones only, or all the chosen ones."""
    config = config or settings()
    chosen = set(config.public_fields if public else config.fields)
    if public:
        chosen &= set(config.fields)
    return [column for column in offered() if column.path in chosen]


def is_on(config: DirectorySettings | None = None) -> bool:
    return (config or settings()).enabled


def is_public(config: DirectorySettings | None = None) -> bool:
    """Whether anyone may see the directory: it is on and at least one field is public."""
    config = config or settings()
    return config.enabled and bool(columns(public=True, config=config))


def is_listed(person) -> bool:
    return scoped(directory_reader(), SOURCE).filter(pk=person.pk).exists()


def type_choices() -> list[tuple[str, str]]:
    """The membership types listed people hold, to filter by."""
    rows = scoped(directory_reader(), "memberships").values_list("type__code", "type__label").distinct()
    return sorted(rows, key=lambda row: str(row[1]).lower())


def search(query: Mapping[str, str], *, public: bool, shown: list[Column] | None = None) -> QuerySet:
    """The listed people matching ``query``: ``q`` (names, and the organization when shown), ``type`` (a membership
    type code, when the type is shown) and the layers' searches, ordered by family then given name."""
    reader = directory_reader()
    shown = columns(public=public) if shown is None else shown
    paths = {column.path for column in shown}
    people = scoped(reader, SOURCE)
    text = (query.get("q") or "").strip()
    if text:
        found = Q()
        for word in text.split()[:5]:
            matches = Q(given_name__icontains=word) | Q(family_name__icontains=word) | Q(preferred_name__icontains=word)
            if _ORGANIZATION in paths:
                at = scoped(reader, "relationships").filter(organization__name__icontains=word)
                matches |= Q(pk__in=at.values("person"))
            found &= matches
        people = people.filter(found)
    code = (query.get("type") or "").strip()
    if code and "memberships.type" in paths:
        people = people.filter(pk__in=scoped(reader, "memberships").filter(type__code=code).values("person"))
    for extra in registry.searches(public=public):
        value = (query.get(extra.key) or "").strip()
        if value:
            people = extra.apply(people, value)
    return people.order_by("family_name", "given_name", "pk")


def rows(people: QuerySet, shown: list[Column], window: slice | None = None) -> list[dict]:
    """Each person as ``{"pk": ..., "values": {path: text}}``; a field reached through several rows (phones, roles)
    joins its values with commas. Only fields the directory reader may see are read. ``window`` pages the people."""
    reader = directory_reader()
    shown = [column for column in shown if can_see(reader, SOURCE, column.path)]
    single = [c for c in shown if not catalogue.resolve(SOURCE, c.path).many]
    names = {f"_f{i}": catalogue.resolve(SOURCE, c.path).expression() for i, c in enumerate(single)}
    read = people.annotate(**names).values("pk", *names)
    if window is not None:
        read = read[window]
    found = [{"pk": row["pk"], "values": {c.path: row[f"_f{i}"] for i, c in enumerate(single)}} for row in read]
    ids = [row["pk"] for row in found]
    for column in shown:
        if column in single:
            continue
        hop, rest = column.path.split(".", 1)
        target = catalogue.source(SOURCE).relation(hop).target
        values: dict[int, list[str]] = defaultdict(list)
        items = scoped(reader, target).filter(person_id__in=ids).order_by("pk")
        for owner, value in items.annotate(_v=catalogue.resolve(target, rest).expression()).values_list(
            "person_id", "_v"
        ):
            if value not in (None, "") and str(value) not in values[owner]:
                values[owner].append(str(value))
        for row in found:
            row["values"][column.path] = ", ".join(values.get(row["pk"], []))
    for row in found:
        row["cells"] = [row["values"].get(c.path) or "" for c in shown]
    return found


def opt_out(person, *, by_staff: bool) -> None:
    OptOut.objects.get_or_create(person=person, defaults={"by_staff": by_staff})


def opt_in(person) -> None:
    for row in OptOut.objects.filter(person=person):
        row.delete()  # one at a time, so the history keeps it
