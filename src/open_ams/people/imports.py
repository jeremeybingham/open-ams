# SPDX-License-Identifier: AGPL-3.0-or-later
"""The people importer (D-0032, D-0136): one row is one person with at most one email address, phone and address.

- **Matching:** on the UUID (a merged person's UUID finds the survivor), the member number, an email address or a
  text custom field. A row with a blank match value creates a person; a UUID that finds nobody is an error.
- **Values:** a blank cell leaves the stored value alone; an import never clears a field. Dates are ``YYYY-MM-DD``
  (Excel dates are read as dates). Custom fields are ``custom.<key>``; yes/no fields take yes, no, true, false, 1, 0.
- **Contact points:** added when the person does not have them yet (email any case, phone by its digits, address by
  first line and postal code); the type is the code in the ``*_type`` column, or the first active type of its kind.
  A new contact point is preferred when the person has no preferred one of that type.
- **Duplicates:** a person created or changed is checked with the matching rules (``duplicates.flag_duplicates``);
  pairs found are flagged for staff, never merged.
"""

import datetime
import re
from collections.abc import Iterable, Mapping
from typing import Any

from django.core.exceptions import ValidationError
from django.db.models import Q
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from open_ams import permissions
from open_ams.core import custom_field_access
from open_ams.core.custom import definitions_for
from open_ams.imports import Action, Importer, ImportField, Outcome, register_importer
from open_ams.people.duplicates import flag_duplicates
from open_ams.people.merge import resolve_person
from open_ams.people.models import Address, ContactKind, ContactType, EmailAddress, Person, Phone
from open_ams.permissions import Access, Subject

PERSON_FIELDS = (
    ("member_number", gettext_lazy("Member number")),
    ("prefix", gettext_lazy("Prefix")),
    ("given_name", gettext_lazy("Given name")),
    ("middle_name", gettext_lazy("Middle name")),
    ("family_name", gettext_lazy("Family name")),
    ("suffix", gettext_lazy("Suffix")),
    ("preferred_name", gettext_lazy("Preferred name")),
    ("birth_date", gettext_lazy("Birth date")),
)
# Import field key → (catalogue source, catalogue field) whose edit right the import needs.
CONTACT_FIELDS = {
    "email": ("email_addresses", "email", gettext_lazy("Email address")),
    "email_type": ("email_addresses", "email", gettext_lazy("Email address type")),
    "phone": ("phones", "number", gettext_lazy("Phone")),
    "phone_extension": ("phones", "extension", gettext_lazy("Phone extension")),
    "phone_type": ("phones", "number", gettext_lazy("Phone type")),
    "address_line1": ("addresses", "line1", gettext_lazy("Address line 1")),
    "address_line2": ("addresses", "line2", gettext_lazy("Address line 2")),
    "address_line3": ("addresses", "line3", gettext_lazy("Address line 3")),
    "address_locality": ("addresses", "locality", gettext_lazy("City or town")),
    "address_region": ("addresses", "region", gettext_lazy("State, province or region")),
    "address_postal_code": ("addresses", "postal_code", gettext_lazy("Postal code")),
    "address_country": ("addresses", "country", gettext_lazy("Country")),
    "address_type": ("addresses", "line1", gettext_lazy("Address type")),
}
_ADD_CONTACT = {
    "email_addresses": "people.add_emailaddress",
    "phones": "people.add_phone",
    "addresses": "people.add_address",
}
# Column names other systems often use; the labels above match too.
_ALIASES = {
    "member_number": (gettext_lazy("Member No"), gettext_lazy("Member ID"), gettext_lazy("Member #")),
    "given_name": (gettext_lazy("First name"), gettext_lazy("First")),
    "middle_name": (gettext_lazy("Middle"), gettext_lazy("Middle initial")),
    "family_name": (gettext_lazy("Last name"), gettext_lazy("Last"), gettext_lazy("Surname")),
    "preferred_name": (gettext_lazy("Nickname"),),
    "birth_date": (gettext_lazy("Date of birth"), gettext_lazy("DOB")),
}
_TRUE, _FALSE = {"yes", "y", "true", "1"}, {"no", "n", "false", "0"}


def _digits(number: str) -> str:
    return re.sub(r"\D", "", number)


class PersonImporter(Importer):
    key = "people"
    label = gettext_lazy("People")

    def _custom(self) -> dict[str, Any]:
        return {f"custom.{d.key}": d for d in definitions_for(Person) if d.active}

    def fields(self) -> list[ImportField]:
        return [
            ImportField("uuid", gettext_lazy("UUID"), help_text=gettext_lazy("Only to match rows to people.")),
            *(ImportField(key, label, aliases=_ALIASES.get(key, ())) for key, label in PERSON_FIELDS),
            *(ImportField(key, label) for key, (_s, _f, label) in CONTACT_FIELDS.items()),
            *(ImportField(key, d.label) for key, d in self._custom().items()),
        ]

    def match_keys(self) -> list[str]:
        text = [k for k, d in self._custom().items() if d.type == d.Type.TEXT]
        return ["uuid", "member_number", "email", *text]

    def check_mapping(self, subject: Subject, fields: Iterable[str]) -> list[str]:
        problems = []
        for permission in ("people.add_person", "people.change_person"):
            if not permissions.can(subject, permission):
                problems.append(_("You may not add or change people."))
                break
        custom = self._custom()
        for key in fields:
            if key == "uuid":
                allowed = permissions.can_see(subject, "people", "uuid")
            elif key in CONTACT_FIELDS:
                source, field, _label = CONTACT_FIELDS[key]
                allowed = permissions.can(subject, _ADD_CONTACT[source]) and permissions.can_edit(
                    subject, source, field
                )
            elif key in custom:
                allowed = custom_field_access(subject, custom[key]) >= Access.EDIT
            else:
                allowed = permissions.can_edit(subject, "people", key)
            if not allowed:
                problems.append(_("You may not import into “%(key)s”.") % {"key": key})
        return problems

    # --- one row ---

    def apply(self, values: Mapping[str, str], *, match_on: str | None, subject: Subject) -> Outcome:
        person = self._find(values, match_on)
        creating = person is None
        if creating:
            person = Person()
        changed = self._set_values(person, values)
        if creating or changed:
            person.full_clean()
            person.save()
        notes = self._add_contacts(person, values)
        action = Action.CREATE if creating else Action.UPDATE if (changed or notes) else Action.UNCHANGED
        duplicates = flag_duplicates(person) if action != Action.UNCHANGED else 0
        if duplicates:
            notes.append(_("%(count)d possible duplicates flagged") % {"count": duplicates})
        return Outcome(action, record=person, duplicates=duplicates, notes=notes)

    def _find(self, values: Mapping[str, str], match_on: str | None) -> Person | None:
        value = values.get(match_on or "", "")
        if not value:
            return None
        if match_on == "uuid":
            person = resolve_person(value)
            if person is None:
                raise ValidationError(_("No person has this UUID."))
            return person
        if match_on == "member_number":
            people = Person.objects.filter(member_number=value)
        elif match_on == "email":
            people = Person.objects.filter(email_addresses__email__iexact=value).distinct()
        else:
            people = Person.objects.filter(**{f"custom__{match_on.removeprefix('custom.')}": value})
        found = list(people[:2])
        if len(found) > 1:
            raise ValidationError(_("More than one person matches this row; it was left alone."))
        return found[0] if found else None

    def _set_values(self, person: Person, values: Mapping[str, str]) -> bool:
        changed = False
        for key, _label in PERSON_FIELDS:
            if key not in values:
                continue
            value: Any = values[key]
            if key == "birth_date":
                try:
                    value = datetime.date.fromisoformat(value)
                except ValueError:
                    raise ValidationError({key: _("Enter a date as YYYY-MM-DD.")}) from None
            if getattr(person, key) != value:
                setattr(person, key, value)
                changed = True
        custom = dict(person.custom or {})
        for key, definition in self._custom().items():
            if key in values:
                value = self._custom_value(definition, values[key])
                if custom.get(definition.key) != value:
                    custom[definition.key] = value
                    changed = True
        person.custom = custom
        return changed

    def _custom_value(self, definition: Any, text: str) -> Any:
        if definition.type == definition.Type.BOOLEAN:
            if text.lower() in _TRUE:
                return True
            if text.lower() in _FALSE:
                return False
            raise ValidationError({"custom": f"{definition.key}: " + _("Enter yes or no.")})
        if definition.type == definition.Type.NUMBER:
            # Cleaned to a number by validate_custom; compare as cleaned so an unchanged value is not a change.
            from open_ams.core import validate_custom

            return validate_custom(Person, {definition.key: text})[definition.key]
        return text

    def _add_contacts(self, person: Person, values: Mapping[str, str]) -> list[str]:
        notes = []
        email = values.get("email")
        if email and not person.email_addresses.filter(email__iexact=email).exists():
            self._create(EmailAddress, person, values.get("email_type"), email=email)
            notes.append(_("email address added"))
        number = values.get("phone")
        if number and not any(_digits(p.number) == _digits(number) for p in person.phones.all()):
            extension = values.get("phone_extension", "")
            self._create(Phone, person, values.get("phone_type"), number=number, extension=extension)
            notes.append(_("phone added"))
        if line1 := values.get("address_line1"):
            postal = values.get("address_postal_code", "")
            if not person.addresses.filter(line1__iexact=line1, postal_code__iexact=postal).exists():
                parts = ("line2", "line3", "locality", "region", "postal_code", "country")
                self._create(
                    Address,
                    person,
                    values.get("address_type"),
                    line1=line1,
                    **{part: values.get(f"address_{part}", "") for part in parts},
                )
                notes.append(_("address added"))
        return notes

    def _create(self, model: Any, person: Person, type_code: str | None, **fields: Any) -> None:
        kinds = ContactType.objects.filter(kind=model.KIND, active=True)
        kind = kinds.filter(code=type_code).first() if type_code else kinds.order_by("order", "label").first()
        if kind is None:
            raise ValidationError({f"{ContactKind(model.KIND).value}_type": _("There is no such type.")})
        preferred = not model.objects.filter(Q(person=person, type=kind, is_preferred=True)).exists()
        point = model(person=person, type=kind, is_preferred=preferred, **fields)
        point.full_clean()
        point.save()


register_importer(PersonImporter())


# --- finding the person a row of another importer is about (credentials, evidence, memberships) ---

ROW_PERSON_KEYS = ("person_uuid", "member_number", "person_email")
ROW_PERSON_FIELDS = (
    ImportField("person_uuid", gettext_lazy("Person UUID")),
    ImportField(
        "member_number", gettext_lazy("Member number"), aliases=(gettext_lazy("Member No"), gettext_lazy("Member ID"))
    ),
    ImportField("person_email", gettext_lazy("Person's email address"), aliases=(gettext_lazy("Email"),)),
)


def person_column_problems(subject: Subject, fields: Iterable[str]) -> list[str]:
    """What stops ``subject`` finding people by the mapped columns: none mapped, or one they may not see."""
    fields = list(fields)
    problems = []
    if not any(key in fields for key in ROW_PERSON_KEYS):
        problems.append(_("Map a column that finds the person: their UUID, member number or email address."))
    where = {
        "person_uuid": ("people", "uuid"),
        "member_number": ("people", "member_number"),
        "person_email": ("email_addresses", "email"),
    }
    for key in fields:
        if key in where and not permissions.can_see(subject, *where[key]):
            problems.append(_("You may not import into “%(key)s”.") % {"key": key})
    return problems


def find_person(values: Mapping[str, str]) -> Person:
    """The person a row names by ``person_uuid``, ``member_number`` or ``person_email``; one, or an error."""
    if value := values.get("person_uuid"):
        person = resolve_person(value)
        if person is None:
            raise ValidationError(_("No person has this UUID."))
        return person
    if value := values.get("member_number"):
        people = Person.objects.filter(member_number=value)
    elif value := values.get("person_email"):
        people = Person.objects.filter(email_addresses__email__iexact=value).distinct()
    else:
        raise ValidationError(_("The row does not say whose record it is."))
    found = list(people[:2])
    if not found:
        raise ValidationError(_("No person matches this row."))
    if len(found) > 1:
        raise ValidationError(_("More than one person matches this row; it was left alone."))
    return found[0]
