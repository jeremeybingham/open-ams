# SPDX-License-Identifier: AGPL-3.0-or-later
"""The memberships importer (D-0032, D-0136, #182): one row is one membership of one person, with at most one term.

- **The person** is found from the row's ``person_uuid`` (a merged person's UUID finds the survivor), ``member_number``
  or ``person_email``, as in the credentials importer; a row that finds nobody, or more than one person, is an error.
  The importer never creates people, and does not import organizations' memberships.
- **Matching** the membership: on its ``uuid``, or on ``type`` (the person's membership of the same type with the same
  association, and the same join date when the row gives one). A row that matches nothing creates a membership.
- **Values:** ``type`` is a membership type code; ``association`` the association's UUID (empty: this association);
  ``status`` a status (applied, provisional, active, lapsed, suspended, terminated, ...), ``active`` when empty on a
  new membership; dates are ``YYYY-MM-DD``. History is kept as given (D-0200): a new membership takes the status and
  end date of the row, without eligibility checks or status moves. A matched membership whose status differs is an
  error: a status changes only through a move (D-0036).
- **Terms:** ``term_start`` (and ``term_end``, or the end the type's rule gives) adds a term granted "imported" when the
  membership has no term starting that day; a term that overlaps another is an error. No term columns, no term.
"""

import datetime
from collections.abc import Iterable, Mapping
from typing import Any

from django.core.exceptions import ValidationError
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from open_ams import permissions
from open_ams.imports import Action, Importer, ImportField, Outcome, register_importer, register_mapping
from open_ams.imports import Mapping as ReadyMapping
from open_ams.memberships.models import Membership, MembershipTerm, MembershipType, Status, default_association
from open_ams.memberships.terms import grant_term
from open_ams.people.imports import ROW_PERSON_FIELDS, ROW_PERSON_KEYS, find_person, person_column_problems
from open_ams.people.models import Organization
from open_ams.permissions import Subject

# Import field → (catalogue source, field) the importing subject must be able to edit.
_EDITS = {
    "type": ("memberships", "type"),
    "association": ("memberships", "type"),  # the association goes with the type, as in the edit service
    "status": ("memberships", "status"),
    "joined_on": ("memberships", "joined_on"),
    "ended_on": ("memberships", "ended_on"),
    "term_start": ("membership_terms", "start_date"),
    "term_end": ("membership_terms", "end_date"),
}
_ACTIONS = ("memberships.add_membership", "memberships.change_membership", "memberships.add_membershipterm")


def _date(values: Mapping[str, str], key: str) -> datetime.date | None:
    value = values.get(key, "")
    if not value:
        return None
    try:
        return datetime.date.fromisoformat(value)
    except ValueError:
        raise ValidationError({key: _("Write the date as YYYY-MM-DD.")}) from None


class MembershipImporter(Importer):
    key = "memberships"
    label = gettext_lazy("Memberships")

    def fields(self) -> list[ImportField]:
        return [
            ImportField("uuid", gettext_lazy("Membership UUID"), help_text=gettext_lazy("Only to match rows.")),
            *ROW_PERSON_FIELDS,
            ImportField(
                "type", gettext_lazy("Membership type code"), required=True, aliases=(gettext_lazy("Membership type"),)
            ),
            ImportField(
                "association", gettext_lazy("Association UUID"), help_text=gettext_lazy("Empty: this association.")
            ),
            ImportField("status", gettext_lazy("Status"), help_text=gettext_lazy("Empty on a new membership: active.")),
            ImportField(
                "joined_on", gettext_lazy("Joined"), required=True,
                aliases=(gettext_lazy("Join date"), gettext_lazy("Member since")),
            ),
            ImportField("ended_on", gettext_lazy("Ended"), aliases=(gettext_lazy("End date"),)),
            ImportField("term_start", gettext_lazy("Term start"), aliases=(gettext_lazy("Paid from"),)),
            ImportField(
                "term_end", gettext_lazy("Term end"),
                aliases=(gettext_lazy("Paid through"), gettext_lazy("Expiry date")),
            ),
        ]  # fmt: skip

    def match_keys(self) -> list[str]:
        return ["uuid", "type"]

    def check_mapping(self, subject: Subject, fields: Iterable[str]) -> list[str]:
        problems = []
        if not all(permissions.can(subject, action) for action in _ACTIONS):
            problems.append(_("You may not add or change memberships and terms."))
        fields = list(fields)
        problems += person_column_problems(subject, fields)
        for key in fields:
            if key in ROW_PERSON_KEYS or key == "uuid":
                continue
            if not permissions.can_edit(subject, *_EDITS[key]):
                problems.append(_("You may not import into “%(key)s”.") % {"key": key})
        if "term_end" in fields and "term_start" not in fields:
            problems.append(_("Map the term start too: a term end alone adds no term."))
        return problems

    def apply(self, values: Mapping[str, str], *, match_on: str | None, subject: Subject) -> Outcome:
        person = find_person(values)
        membership_type = self._type(values)
        association = self._association(values)
        joined_on, ended_on = _date(values, "joined_on"), _date(values, "ended_on")
        status = values.get("status", "")
        if status and status not in Status.values:
            raise ValidationError({"status": _("There is no status with this code.")})
        membership = self._find(person, values, match_on, membership_type, association, joined_on)
        creating = membership is None
        changed = False
        if creating:
            if membership_type is None or joined_on is None:
                raise ValidationError(_("A new membership needs its type and join date."))
            membership = Membership(
                person=person,
                type=membership_type,
                association=association,
                status=status or Status.ACTIVE,
                joined_on=joined_on,
                ended_on=ended_on,
            )
            changed = True
        else:
            if status and status != membership.status:
                raise ValidationError(
                    {"status": _("The status differs from the stored one: change it with a status move.")}
                )
            if joined_on and joined_on != membership.joined_on:
                membership.joined_on, changed = joined_on, True
            if ended_on and ended_on != membership.ended_on:
                membership.ended_on, changed = ended_on, True
        if changed:
            membership.full_clean()
            membership.save()
        notes = []
        if term_start := _date(values, "term_start"):
            if not membership.terms.filter(start_date=term_start).exists():
                grant_term(
                    membership,
                    MembershipTerm.Granted.IMPORT,
                    start=term_start,
                    end=_date(values, "term_end"),
                    check=False,
                )
                changed = True
            elif values.get("term_end"):
                notes.append(_("A term starting that day is already there; it was left as it is."))
        action = Action.CREATE if creating else Action.UPDATE if changed else Action.UNCHANGED
        return Outcome(action, record=membership, notes=notes)

    def _type(self, values: Mapping[str, str]) -> MembershipType | None:
        code = values.get("type", "")
        if not code:
            return None
        found = MembershipType.objects.filter(code=code).first()
        if found is None:
            raise ValidationError({"type": _("There is no membership type with this code.")})
        return found

    def _association(self, values: Mapping[str, str]) -> Organization | None:
        value = values.get("association", "")
        if not value:
            return default_association()
        try:
            found = Organization.objects.filter(uuid=value, kind=Organization.Kind.ASSOCIATION).first()
        except ValidationError:
            found = None
        if found is None:
            raise ValidationError({"association": _("No association has this UUID.")})
        return found

    def _find(
        self,
        person: Any,
        values: Mapping[str, str],
        match_on: str | None,
        membership_type: MembershipType | None,
        association: Organization | None,
        joined_on: datetime.date | None,
    ) -> Membership | None:
        value = values.get(match_on or "", "")
        if not value:
            return None
        if match_on == "uuid":
            try:
                membership = Membership.objects.filter(uuid=value).first()
            except ValidationError:
                membership = None
            if membership is None or membership.person_id != person.pk:
                raise ValidationError(_("This person has no membership with this UUID."))
            return membership
        found = Membership.objects.filter(person=person, type=membership_type, association=association)
        if joined_on is not None:
            found = found.filter(joined_on=joined_on)
        rows = list(found.order_by("-joined_on")[:2])
        if len(rows) > 1:
            raise ValidationError(_("The person has more than one membership of this type: give the join date."))
        return rows[0] if rows else None


register_importer(MembershipImporter())
register_mapping(
    ReadyMapping(
        "simple_memberships",
        importer="memberships",
        label=gettext_lazy("Simple membership file"),
        columns={
            "Member number": "member_number",
            "Membership type": "type",
            "Status": "status",
            "Joined": "joined_on",
            "Ended": "ended_on",
            "Term start": "term_start",
            "Term end": "term_end",
        },
        match_on="type",
    )
)
