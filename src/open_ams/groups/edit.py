# SPDX-License-Identifier: AGPL-3.0-or-later
"""Adding and changing groups and the terms persons serve in them (#186, D-0028, D-0196, D-0198).

Staff screens and the API write through here, so the same checks hold whoever acts:

- **Actions:** ``groups.add_group`` and ``groups.change_group`` for groups, ``groups.add_groupmembership`` and
  ``groups.change_groupmembership`` for terms. Terms are never deleted: past terms stay (D-0028); a term is ended.
- **Records:** the group, the person and a parent group must be among the rows the subject's scopes allow;
  otherwise ``PermissionDenied``.
- **Fields:** every field given must be one the subject may edit (D-0106); otherwise ``FieldNotEditable``.
- **Content:** the models' own checks (``full_clean``): dates in order, no group its own ancestor, and the same
  person never in the same position twice over the same days; ``ValidationError``.
"""

import contextlib
import datetime
from collections.abc import Iterator, Mapping
from typing import Any

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import models, transaction
from django.utils.translation import gettext as _

from open_ams import history
from open_ams.groups.models import Group, GroupMembership, GroupType, Position, association_today
from open_ams.people.edit import FieldNotEditable
from open_ams.people.models import Person
from open_ams.permissions import Subject, can, can_edit, scoped

GROUP_FIELDS = ("name", "type", "parent", "description", "start_date", "end_date", "visibility")
TERM_FIELDS = ("position", "start_date", "end_date")
# A group's parent goes with its type: whoever may change the type may change the parent (as for an organization).
ALIASES = {"parent": "type"}


def _require(by: Subject, *permissions: str) -> None:
    for permission in permissions:
        if not can(by, permission):
            raise PermissionDenied(permission)


def _in_scope(by: Subject, source: str, record: models.Model) -> None:
    if record.pk is None or not scoped(by, source, type(record).objects.filter(pk=record.pk)).exists():
        raise PermissionDenied(source)


def _check_fields(by: Subject, source: str, names: Any, aliases: Mapping[str, str] | None = None) -> None:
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


def today() -> datetime.date:
    return association_today()


# --- groups ---


def _group_values(by: Subject, values: Mapping[str, Any]) -> dict[str, Any]:
    unknown = set(values) - set(GROUP_FIELDS)
    if unknown:
        raise ValidationError({name: _("Not a field of a group.") for name in sorted(unknown)})
    _check_fields(by, "groups", values, ALIASES)
    if values.get("type") is not None and not isinstance(values["type"], GroupType):
        raise ValidationError({"type": _("Choose a group type.")})
    if values.get("parent") is not None:
        _in_scope(by, "groups", values["parent"])
    return dict(values)


def create_group(*, by: Subject, values: Mapping[str, Any]) -> Group:
    _require(by, "groups.add_group")
    values = _group_values(by, values)
    group = Group(**values)
    with _writing(by):
        group.full_clean()
        group.save()
    return group


def change_group(group: Group, *, by: Subject, values: Mapping[str, Any]) -> Group:
    """Change the fields given; the others keep their value."""
    _require(by, "groups.change_group")
    _in_scope(by, "groups", group)
    values = _group_values(by, values)
    for name, value in values.items():
        setattr(group, name, value)
    with _writing(by):
        group.full_clean()
        group.save()
    return group


# --- terms ---


def add_member(
    group: Group,
    person: Person,
    position: Position,
    *,
    by: Subject,
    start_date: datetime.date | None = None,
    end_date: datetime.date | None = None,
) -> GroupMembership:
    """Put a person in a group in a position: a new term from ``start_date`` (today when empty). Giving a person
    another position is the same call; the person may hold several at once."""
    _require(by, "groups.add_groupmembership")
    _in_scope(by, "groups", group)
    _in_scope(by, "people", person)
    _check_fields(by, "group_memberships", TERM_FIELDS)
    if not position.active:
        raise ValidationError({"position": _("This position takes no new terms.")})
    term = GroupMembership(
        group=group, person=person, position=position, start_date=start_date or today(), end_date=end_date
    )
    with _writing(by):
        term.full_clean()
        term.save()
    return term


def change_term(
    term: GroupMembership,
    *,
    by: Subject,
    position: Position | None = None,
    start_date: datetime.date | None = None,
    end_date: datetime.date | None = None,
    clear_end: bool = False,
) -> GroupMembership:
    """Correct a term; what is not given keeps its value (``clear_end`` reopens an ended term)."""
    _require(by, "groups.change_groupmembership")
    _in_scope(by, "group_memberships", term)
    given = {"position": position, "start_date": start_date, "end_date": end_date}
    _check_fields(
        by, "group_memberships", [n for n, v in given.items() if v is not None or (n == "end_date" and clear_end)]
    )
    if position is not None:
        term.position = position
    if start_date is not None:
        term.start_date = start_date
    if end_date is not None:
        term.end_date = end_date
    elif clear_end:
        term.end_date = None
    with _writing(by):
        term.full_clean()
        term.save()
    return term


def end_term(term: GroupMembership, *, by: Subject, on: datetime.date | None = None) -> GroupMembership:
    """End one term on ``on`` (today when empty): the person gives up that position, any other stays."""
    on = on or today()
    if term.end_date is not None and term.end_date < on:
        raise ValidationError(_("This term has ended already."))
    return change_term(term, by=by, end_date=on)


def end_membership(
    group: Group, person: Person, *, by: Subject, on: datetime.date | None = None
) -> list[GroupMembership]:
    """End every term the person has in force in the group on ``on`` (today when empty): they leave the group."""
    _require(by, "groups.change_groupmembership")
    _in_scope(by, "groups", group)
    _in_scope(by, "people", person)
    on = on or today()
    rows = scoped(by, "group_memberships", GroupMembership.objects.filter(group=group, person=person).current(on))
    ended = []
    with _writing(by):
        for term in rows:
            if term.start_date and term.start_date > on:
                continue
            ended.append(change_term(term, by=by, end_date=on))
    if not ended:
        raise ValidationError(_("This person has no term in this group on that date."))
    return ended


# --- reading ---


def roster(by: Subject, group: Group, on: datetime.date | None = None) -> models.QuerySet:
    """The terms in force in the group on ``on`` (today when empty), as the subject may see them."""
    rows = GroupMembership.objects.filter(group=group).current(on or today())
    return scoped(by, "group_memberships", rows).select_related("person", "position")
