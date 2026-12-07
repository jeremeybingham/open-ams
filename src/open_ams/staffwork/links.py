# SPDX-License-Identifier: AGPL-3.0-or-later
"""The records a task can be linked to (#187, D-0205).

A module registers a kind of record with ``register(Model, label, url_name, permission, source, name)``: its label,
the URL name of its page (taking the record's primary key), the permission to see it, its catalogue source for the
record scope and ``name(subject, record)``, what to call one record (as far as the field policy lets the subject see;
without it the label stands for the name). A task shows its link only to staff who may see that record. People and
organizations are registered here; a module above this one registers its own from its ``AppConfig.ready``.
"""

from collections.abc import Callable
from dataclasses import dataclass

from django.contrib.contenttypes.models import ContentType
from django.db import models
from django.urls import reverse
from django.utils.functional import Promise
from django.utils.translation import gettext_lazy as _

from open_ams.permissions import Subject, can, scoped


@dataclass(frozen=True)
class LinkKind:
    model: type[models.Model]
    label: str | Promise
    url_name: str
    permission: str
    source: str
    name: Callable[[Subject, models.Model], str] | None = None


_KINDS: dict[str, LinkKind] = {}


def register(
    model: type[models.Model],
    label: str | Promise,
    url_name: str,
    permission: str,
    source: str,
    name: Callable[[Subject, models.Model], str] | None = None,
) -> None:
    key = model._meta.label_lower
    if key in _KINDS:
        raise ValueError(f"task link kind {key!r} is registered twice")
    _KINDS[key] = LinkKind(model, label, url_name, permission, source, name)


def kinds() -> list[LinkKind]:
    return list(_KINDS.values())


def kind_of(model: type[models.Model]) -> LinkKind | None:
    return _KINDS.get(model._meta.label_lower)


def register_core() -> None:
    from open_ams.people.models import Organization, Person
    from open_ams.people.staff_edit import record_name

    register(Person, _("Person"), "open_ams_people:member", "people.view_person", "people", record_name)
    register(
        Organization,
        _("Organization"),
        "open_ams_people:organization",
        "people.view_organization",
        "organizations",
        record_name,
    )


def content_type(record: models.Model) -> ContentType:
    return ContentType.objects.get_for_model(record)


def resolve(subject: Subject, link_type_id: int | None, link_id: int | None) -> tuple[str, str] | None:
    """(name, url) of the linked record when the subject may see it, else ``None``."""
    if link_type_id is None or link_id is None:
        return None
    model = ContentType.objects.get_for_id(link_type_id).model_class()
    kind = _KINDS.get(model._meta.label_lower) if model else None
    if kind is None or not can(subject, kind.permission):
        return None
    record = scoped(subject, kind.source, kind.model.objects.all()).filter(pk=link_id).first()
    if record is None:
        return None
    name = kind.name(subject, record) if kind.name else str(kind.label)
    return name, reverse(kind.url_name, args=[link_id])


def by_name(name: str) -> LinkKind | None:
    """The kind whose model has this name (``person``, ``organization``), for ``?link=person:12`` in a URL."""
    return next((k for k in _KINDS.values() if k.model._meta.model_name == name), None)
