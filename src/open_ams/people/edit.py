# SPDX-License-Identifier: AGPL-3.0-or-later
"""Adding and changing people, organizations, their contact points and relationships (#181, D-0196, D-0198).

Staff screens, the API and the member portal all write through here, so the same checks hold whoever acts:

- **Actions:** staff and API clients need the action permission (``people.add_person``, ``people.change_phone``...);
  a member holds none and changes only their own record, as their record scopes allow. Adding a person or an
  organization, and adding or ending a relationship, always needs the permission.
- **Fields:** every field given must be one the subject may edit under the field policy (D-0106), or the change is
  refused with ``FieldNotEditable`` naming the fields; custom fields (``custom``) under their own rules (D-0026). An
  organization's parent goes with its kind: whoever may change the kind may change the parent.
- **Records:** the record changed, the person or organization a row is added to, and a parent organization must be
  among the rows the subject's scopes allow; otherwise ``PermissionDenied``.
- **Content:** the model's own checks (``full_clean``) and the custom field definitions; ``ValidationError``.

One preferred contact point per owner and type: a new preferred one takes over. One current primary relationship per
person: a new primary one takes over. A new person, and a person whose email address or phone changes, is checked
against the duplicate rules (D-0030): possible duplicates are flagged for staff, never refused.

Changes made by an API client carry its id in the change history (``api_client``); a staff user's request carries
the user already.
"""

import contextlib
import datetime
from collections.abc import Iterator, Mapping
from typing import Any

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import models, transaction
from django.utils.translation import gettext as _

from open_ams import history
from open_ams.core.codes import valid_codes
from open_ams.core.custom import custom_field_access, definitions_for, validate_custom
from open_ams.people.duplicates import flag_duplicates
from open_ams.people.models import (
    Address,
    ContactPoint,
    ContactType,
    EmailAddress,
    Organization,
    Person,
    Phone,
    Relationship,
    RelationshipRole,
)
from open_ams.permissions import Access, Actor, Subject, can, can_edit, scoped

PERSON_FIELDS = (
    "member_number",
    "prefix",
    "given_name",
    "middle_name",
    "family_name",
    "suffix",
    "preferred_name",
    "birth_date",
)
ORGANIZATION_FIELDS = ("name", "kind", "parent", "website")
# Catalogue source, the fields that may be given (in form order), and those needed to add or remove a row.
CONTACT_KINDS: dict[type[ContactPoint], tuple[str, tuple[str, ...], tuple[str, ...]]] = {
    EmailAddress: ("email_addresses", ("email", "type", "is_preferred"), ("email", "type")),
    Phone: ("phones", ("number", "extension", "type", "no_calls", "no_texts", "is_preferred"), ("number", "type")),
    Address: (
        "addresses",
        ("line1", "line2", "line3", "locality", "region", "postal_code", "country", "type", "no_mail", "is_preferred"),
        ("line1", "type"),
    ),
}


class FieldNotEditable(PermissionDenied):
    """Fields the subject may not edit were given; ``fields`` names them."""

    def __init__(self, fields: list[str]) -> None:
        self.fields = sorted(fields)
        super().__init__(_("You may not change: %(fields)s.") % {"fields": ", ".join(self.fields)})


def source_of(model: type[models.Model]) -> str:
    return CONTACT_KINDS[model][0]


# --- checks ---


def _require(by: Subject, permission: str) -> None:
    if not can(by, permission):
        raise PermissionDenied(permission)


def _may_change(by: Subject, permission: str) -> None:
    """Members change their own rows without action permissions: their scopes and the field policy decide."""
    if by.actor is not Actor.MEMBER:
        _require(by, permission)


def _in_scope(by: Subject, source: str, record: models.Model) -> None:
    if record.pk is None or not scoped(by, source, type(record).objects.filter(pk=record.pk)).exists():
        raise PermissionDenied(source)


def _check_fields(by: Subject, source: str, names: Any, *, aliases: Mapping[str, str] | None = None) -> None:
    aliases = aliases or {}
    refused = [name for name in names if not can_edit(by, source, aliases.get(name, name))]
    if refused:
        raise FieldNotEditable(refused)


@contextlib.contextmanager
def _writing(by: Subject) -> Iterator[None]:
    """One transaction; an API client's id goes into the change history (no personal data, D-0099)."""
    client = getattr(by.client, "pk", None)
    with transaction.atomic(), history.context(api_client=client) if client else contextlib.nullcontext():
        yield


def _assign(record: models.Model, values: Mapping[str, Any]) -> None:
    for name, value in values.items():
        field = record._meta.get_field(name)
        if value is None and isinstance(field, models.CharField) and not field.null:
            value = ""  # an empty text field is stored as "", never null
        setattr(record, name, value)


def _apply_custom(record: Any, by: Subject, custom: Mapping[str, Any] | None) -> None:
    """Set (or clear, with ``None`` or ``""``) the custom fields named in ``custom``; the others keep their value."""
    if not custom:
        return
    definitions = {d.key: d for d in definitions_for(type(record))}
    unknown = [key for key in custom if key not in definitions]
    if unknown:
        message = _("%(key)s: There is no custom field with this key.")
        raise ValidationError({"custom": [message % {"key": key} for key in unknown]})
    refused = [
        f"custom.{key}"
        for key in custom
        if not definitions[key].active or custom_field_access(by, definitions[key]) < Access.EDIT
    ]
    if refused:
        raise FieldNotEditable(refused)
    values = dict(record.custom)
    for key, value in custom.items():
        if value is None or value == "":
            values.pop(key, None)
        else:
            values[key] = value.isoformat() if isinstance(value, datetime.date) else value
    record.custom = validate_custom(type(record), values)


def _not_locked(record: models.Model, by: Subject, values: Any = None) -> None:
    """Refuse a change to a detail of this install's association that the environment sets (D-0206); the sync, which
    writes them, is not refused."""
    if by.actor is Actor.SYNC or not isinstance(record, Organization | ContactPoint):
        return
    from open_ams.people.federation import locked

    found = locked(record)
    if values is not None and isinstance(record, Organization):
        found &= set(values)
    if found:
        raise ValidationError(_("This detail of the association is set in the server's environment; change it there."))


def _save(record: models.Model) -> None:
    record.full_clean()
    record.save()


# --- people ---


def create_person(*, by: Subject, values: Mapping[str, Any], custom: Mapping[str, Any] | None = None) -> Person:
    """Add a person; flags possible duplicates (D-0030)."""
    _require(by, "people.add_person")
    _only(values, PERSON_FIELDS)
    _check_fields(by, "people", values)
    person = Person()
    _assign(person, values)
    with _writing(by):
        _apply_custom(person, by, custom)
        _save(person)
        flag_duplicates(person)
    return person


def update_person(
    person: Person, *, by: Subject, values: Mapping[str, Any], custom: Mapping[str, Any] | None = None
) -> Person:
    """Change the given fields of a person; the others keep their value."""
    _may_change(by, "people.change_person")
    _in_scope(by, "people", person)
    _only(values, PERSON_FIELDS)
    _check_fields(by, "people", values)
    _assign(person, values)
    with _writing(by):
        _apply_custom(person, by, custom)
        _save(person)
    return person


# --- organizations ---


def _parent(by: Subject, values: Mapping[str, Any]) -> None:
    parent = values.get("parent")
    if parent is not None:
        _in_scope(by, "organizations", parent)


def create_organization(
    *, by: Subject, values: Mapping[str, Any], custom: Mapping[str, Any] | None = None
) -> Organization:
    _require(by, "people.add_organization")
    _only(values, ORGANIZATION_FIELDS)
    _check_fields(by, "organizations", values, aliases={"parent": "kind"})
    _parent(by, values)
    organization = Organization()
    _assign(organization, values)
    with _writing(by):
        _apply_custom(organization, by, custom)
        _save(organization)
    return organization


def update_organization(
    organization: Organization,
    *,
    by: Subject,
    values: Mapping[str, Any],
    custom: Mapping[str, Any] | None = None,
) -> Organization:
    _require(by, "people.change_organization")
    _in_scope(by, "organizations", organization)
    _not_locked(organization, by, values)
    _only(values, ORGANIZATION_FIELDS)
    _check_fields(by, "organizations", values, aliases={"parent": "kind"})
    _parent(by, values)
    _assign(organization, values)
    with _writing(by):
        _apply_custom(organization, by, custom)
        _save(organization)
    return organization


# --- contact points ---


def _owner_source(owner: Person | Organization) -> str:
    return "people" if isinstance(owner, Person) else "organizations"


def _contact_type(model: type[ContactPoint], value: Any, current: int | None) -> Any:
    """A contact type given as a row or as its code (the API). Only active types, or the row's current one."""
    if value is None or isinstance(value, ContactType):
        return value
    found = ContactType.objects.filter(kind=model.KIND, code=value).first()
    if found is None or not (found.active or found.pk == current):
        refusal = _("There is no contact type with this code for this kind.")
        raise ValidationError({"type": f"{refusal} {valid_codes(ContactType.objects.filter(kind=model.KIND))}"})
    return found


def _take_over_preferred(row: ContactPoint) -> None:
    """The new preferred row of its owner and type takes over from the old one (a unique index allows one)."""
    if not row.is_preferred:
        return
    owner = {"person_id": row.person_id} if row.person_id else {"organization_id": row.organization_id}
    others = type(row).objects.filter(**owner, type_id=row.type_id, is_preferred=True).exclude(pk=row.pk)
    for other in others:
        other.is_preferred = False
        other.save(update_fields=["is_preferred", "updated_at"])


def _after_contact(row: ContactPoint) -> None:
    if row.person_id and isinstance(row, EmailAddress | Phone):
        flag_duplicates(row.person)


def add_contact(
    owner: Person | Organization, model: type[ContactPoint], *, by: Subject, values: Mapping[str, Any]
) -> ContactPoint:
    """Add an email address, phone or address to a person or an organization."""
    source, allowed, needed = CONTACT_KINDS[model]
    _may_change(by, f"people.add_{model._meta.model_name}")
    if by.actor is Actor.MEMBER and not isinstance(owner, Person):
        # A member sees the organizations they belong to, but their contact points are their own (own_* scopes).
        raise PermissionDenied(source)
    _in_scope(by, _owner_source(owner), owner)
    _only(values, allowed)
    _check_fields(by, source, {*values, *needed})
    values = {**values, "type": _contact_type(model, values.get("type"), None)}
    row = model(**{"person" if isinstance(owner, Person) else "organization": owner})
    _assign(row, values)
    with _writing(by):
        row.is_preferred = bool(row.is_preferred)
        _save_contact(row)
    return row


def update_contact(row: ContactPoint, *, by: Subject, values: Mapping[str, Any]) -> ContactPoint:
    model = type(row)
    source, allowed, _needed = CONTACT_KINDS[model]
    _may_change(by, f"people.change_{model._meta.model_name}")
    _in_scope(by, source, row)
    _not_locked(row, by)
    _only(values, allowed)
    _check_fields(by, source, values)
    if "type" in values:
        values = {**values, "type": _contact_type(model, values["type"], row.type_id)}
    _assign(row, values)
    with _writing(by):
        _save_contact(row)
    return row


def _save_contact(row: ContactPoint) -> None:
    row.full_clean(validate_constraints=False)  # the preferred row is handed over first
    _take_over_preferred(row)
    row.save()
    _after_contact(row)


def remove_contact(row: ContactPoint, *, by: Subject) -> None:
    model = type(row)
    source, _allowed, needed = CONTACT_KINDS[model]
    _may_change(by, f"people.delete_{model._meta.model_name}")
    _in_scope(by, source, row)
    _not_locked(row, by)
    _check_fields(by, source, needed)
    with _writing(by):
        row.delete()


# --- relationships (D-0027) ---


def add_relationship(
    person: Person,
    organization: Organization,
    *,
    by: Subject,
    role: RelationshipRole,
    start_date: datetime.date | None = None,
    is_primary: bool = False,
) -> Relationship:
    """Start a relationship between a person and an organization. A new primary one takes over from the person's
    current primary relationship, which stays as a plain one."""
    _require(by, "people.add_relationship")
    _in_scope(by, "people", person)
    _in_scope(by, "organizations", organization)
    _check_fields(by, "relationships", ("role", "start_date", "is_primary"))
    row = Relationship(person=person, organization=organization, role=role, start_date=start_date)
    row.is_primary = is_primary
    with _writing(by):
        row.full_clean(validate_constraints=False)
        if is_primary:
            current = Relationship.objects.filter(person=person, is_primary=True, end_date__isnull=True)
            for other in current:
                other.is_primary = False
                other.save(update_fields=["is_primary", "updated_at"])
        row.save()
    return row


def end_relationship(row: Relationship, *, by: Subject, end_date: datetime.date) -> Relationship:
    """End a relationship on ``end_date``; it stays in the person's past relationships."""
    _require(by, "people.change_relationship")
    _in_scope(by, "relationships", row)
    _check_fields(by, "relationships", ("end_date",))
    row.end_date = end_date
    with _writing(by):
        _save(row)
    return row


def _only(values: Mapping[str, Any], allowed: tuple[str, ...]) -> None:
    unknown = [name for name in values if name not in allowed]
    if unknown:
        raise ValidationError({name: _("This field cannot be set here.") for name in unknown})
