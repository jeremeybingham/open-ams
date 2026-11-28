# SPDX-License-Identifier: AGPL-3.0-or-later
"""The credentials importer (D-0136, D-0165): one row is one credential of one person.

- **The person** is found from the row's ``person_uuid`` (a merged person's UUID finds the survivor), ``member_number``
  or ``person_email``, in that order of the columns mapped; a row that finds nobody, or more than one person, is an
  error. The importer never creates people: import them first with the people importer.
- **Matching** the credential: on its ``uuid``, or on ``number`` (the person's credential of the same type, number and
  region). A row with a blank match value, or a number the person does not hold yet, creates a credential.
- **Values:** a blank cell leaves the stored value alone. ``type`` is a credential type code; ``status`` a status code
  (active, pending, suspended, revoked, inactive); dates are ``YYYY-MM-DD``. ``issuer_name`` is the issuer as text.
  A credential the import creates or changes gets the source "import".
"""

import datetime
from collections.abc import Iterable, Mapping
from typing import Any

from django.core.exceptions import ValidationError
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from open_ams import permissions
from open_ams.imports import Action, Importer, ImportField, Outcome, register_importer
from open_ams.people.merge import resolve_person
from open_ams.people.models import Person
from open_ams.permissions import Subject
from open_ams.requirements.models import Credential, CredentialSource, CredentialStatus, CredentialType

_PERSON_KEYS = ("person_uuid", "member_number", "person_email")
_VALUES = ("number", "region", "issuer_name", "issued_on", "expires_on", "status")
_DATES = ("issued_on", "expires_on")


class CredentialImporter(Importer):
    key = "credentials"
    label = gettext_lazy("Credentials")

    def fields(self) -> list[ImportField]:
        return [
            ImportField("uuid", gettext_lazy("Credential UUID"), help_text=gettext_lazy("Only to match rows.")),
            ImportField("person_uuid", gettext_lazy("Person UUID")),
            ImportField(
                "member_number", gettext_lazy("Member number"),
                aliases=(gettext_lazy("Member No"), gettext_lazy("Member ID")),
            ),
            ImportField("person_email", gettext_lazy("Person's email address"), aliases=(gettext_lazy("Email"),)),
            ImportField(
                "type", gettext_lazy("Credential type code"), required=True,
                aliases=(gettext_lazy("Credential type"), gettext_lazy("Type")),
            ),
            ImportField(
                "number", gettext_lazy("Number"), aliases=(gettext_lazy("License number"), gettext_lazy("License #"))
            ),
            ImportField("region", gettext_lazy("Region"), aliases=(gettext_lazy("State"), gettext_lazy("Province"))),
            ImportField("issuer_name", gettext_lazy("Issuer"), aliases=(gettext_lazy("Issued by"),)),
            ImportField("issued_on", gettext_lazy("Issued"), aliases=(gettext_lazy("Issue date"),)),
            ImportField(
                "expires_on", gettext_lazy("Expires"),
                aliases=(gettext_lazy("Expiry date"), gettext_lazy("Expiration date")),
            ),
            ImportField("status", gettext_lazy("Status")),
        ]  # fmt: skip

    def match_keys(self) -> list[str]:
        return ["uuid", "number"]

    def check_mapping(self, subject: Subject, fields: Iterable[str]) -> list[str]:
        problems = []
        if not all(
            permissions.can(subject, p) for p in ("requirements.add_credential", "requirements.change_credential")
        ):
            problems.append(_("You may not add or change credentials."))
        fields = list(fields)
        if not any(key in fields for key in _PERSON_KEYS):
            problems.append(_("Map a column that finds the person: their UUID, member number or email address."))
        for key in fields:
            if key in _PERSON_KEYS:
                source, field = {
                    "person_uuid": ("people", "uuid"),
                    "member_number": ("people", "member_number"),
                    "person_email": ("email_addresses", "email"),
                }[key]
                allowed = permissions.can_see(subject, source, field)
            else:
                allowed = permissions.can_edit(subject, "credentials", key) or key == "uuid"
            if not allowed:
                problems.append(_("You may not import into “%(key)s”.") % {"key": key})
        return problems

    def apply(self, values: Mapping[str, str], *, match_on: str | None, subject: Subject) -> Outcome:
        person = self._person(values)
        credential = self._find(person, values, match_on)
        creating = credential is None
        if creating:
            type_code = values.get("type", "")
            if not type_code:
                raise ValidationError({"type": _("A new credential needs its type.")})
            credential = Credential(person=person, source=CredentialSource.IMPORT)
        changed = self._set_values(credential, values)
        if creating or changed:
            credential.source = CredentialSource.IMPORT
            credential.full_clean()
            credential.save()
        action = Action.CREATE if creating else Action.UPDATE if changed else Action.UNCHANGED
        return Outcome(action, record=credential)

    def _person(self, values: Mapping[str, str]) -> Person:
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
            raise ValidationError(_("The row does not say whose credential it is."))
        found = list(people[:2])
        if not found:
            raise ValidationError(_("No person matches this row."))
        if len(found) > 1:
            raise ValidationError(_("More than one person matches this row; it was left alone."))
        return found[0]

    def _find(self, person: Person, values: Mapping[str, str], match_on: str | None) -> Credential | None:
        value = values.get(match_on or "", "")
        if not value:
            return None
        if match_on == "uuid":
            try:
                credential = Credential.objects.filter(uuid=value).first()
            except ValidationError:
                credential = None
            if credential is None or credential.person_id != person.pk:
                raise ValidationError(_("This person has no credential with this UUID."))
            return credential
        found = Credential.objects.filter(
            person=person, type__code=values.get("type", ""), number=value, region=values.get("region", "")
        )
        return found.first()

    def _set_values(self, credential: Credential, values: Mapping[str, str]) -> bool:
        changed = False
        if type_code := values.get("type"):
            kind = CredentialType.objects.filter(code=type_code).first()
            if kind is None:
                raise ValidationError({"type": _("There is no credential type with this code.")})
            if credential.type_id != kind.pk:
                credential.type = kind
                changed = True
        for key in _VALUES:
            if key not in values:
                continue
            value: Any = values[key]
            if key in _DATES:
                try:
                    value = datetime.date.fromisoformat(value)
                except ValueError:
                    raise ValidationError({key: _("Enter a date as YYYY-MM-DD.")}) from None
            if key == "status":
                value = value.lower()
                if value not in CredentialStatus.values:
                    raise ValidationError({"status": _("There is no such status.")})
            if getattr(credential, key) != value:
                setattr(credential, key, value)
                changed = True
        return changed


register_importer(CredentialImporter())
