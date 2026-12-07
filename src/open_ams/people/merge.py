# SPDX-License-Identifier: AGPL-3.0-or-later
"""Merging two people into one (D-0030, D-0135). Only staff with ``people.merge_person`` merge; nothing merges by
itself.

``merge_people(survivor, merged, by=staff(user), take=[...])``:

- **Values:** the survivor keeps its own values, except the fields named in ``take`` (``"given_name"``,
  ``"custom.<key>"``...), which come from the merged person. A field empty on the survivor is filled from the merged
  person; a custom field only the merged person has is kept. Every value taken is listed on the merge record.
- **Records:** every row that points to the merged person moves to the survivor, including rows of modules above
  people and of layers, which the code finds by walking the relations (history tables excepted). The merged
  person's preferred contact points and primary relationship stay as plain rows when the survivor already has them.
  A login moves only if the survivor has none; when both have one the merge is refused.
- **Repeated contact points:** an email address (any case), phone (same digits and extension) or postal address (same
  parts, any case or spacing) the survivor already has does not move: it is deleted, and the survivor's row keeps its
  type and preferred flag. "No calls", "no texts" and "no mail" carry over to the row that stays, and rows pointing to
  the deleted one (sent messages) point to it instead. The merge record lists them by kind and UUID (``dropped``).
- **Conflicts:** before anything moves, ``person_merging`` is sent; a module whose rows cannot simply move (two
  overlapping terms in the same position, say) raises ``ValidationError`` to refuse the merge, or fixes them.
- **Afterwards:** the merged person is deleted; its UUID redirects to the survivor (``resolve_person``) and its
  history stays readable with the survivor's (``history_of``). ``person_merged`` is sent inside the transaction:
  a layer reports the merge to an outside system from a job (``open_ams.jobs``), which is queued in the same
  transaction.
"""

import re
import uuid
from collections.abc import Iterable

import django.dispatch
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import models, transaction
from django.utils.translation import gettext as _

from open_ams import history, permissions
from open_ams.people.models import (
    Address,
    ContactPoint,
    DuplicatePair,
    EmailAddress,
    Person,
    PersonMerge,
    Phone,
    Relationship,
)
from open_ams.permissions import Subject

# Sent with ``survivor`` and ``merged`` (both still in the database) before any row moves.
person_merging = django.dispatch.Signal()
# Sent with ``survivor``, ``merge`` (the PersonMerge) and ``merged_pk`` after the merge, in the same transaction.
person_merged = django.dispatch.Signal()

PERMISSION = "people.merge_person"

# The values staff choose between: everything a person holds itself, except keys, the login and timestamps.
CHOOSABLE = (
    "member_number",
    "prefix",
    "given_name",
    "middle_name",
    "family_name",
    "suffix",
    "preferred_name",
    "birth_date",
)
_SKIP = (DuplicatePair,)
CONTACT_MODELS = (EmailAddress, Phone, Address)
_OPT_OUTS = ("no_calls", "no_texts", "no_mail")
_ADDRESS_PARTS = ("line1", "line2", "line3", "locality", "region", "postal_code", "country")


def _text(value: str) -> str:
    return " ".join(value.split()).casefold()


def _same_as(point: ContactPoint) -> tuple[str, ...]:
    """What makes two contact points of one kind the same one, however it was typed."""
    if isinstance(point, EmailAddress):
        return (_text(point.email),)
    if isinstance(point, Phone):
        digits = re.sub(r"[^0-9]", "", point.number)
        return (digits or _text(point.number), re.sub(r"[^0-9]", "", point.extension))
    return tuple(_text(getattr(point, part)) for part in _ADDRESS_PARTS)


def repeated_contact_points(
    model: type[ContactPoint], survivor: Person, merged: Person
) -> list[tuple[ContactPoint, ContactPoint]]:
    """The merged person's rows of one kind that a merge would delete, each with the row that stays in its place: the
    survivor's own, or an earlier one of the merged person's."""
    kept: dict[tuple[str, ...], ContactPoint] = {}
    for point in model.objects.filter(person=survivor):
        kept.setdefault(_same_as(point), point)
    repeated = []
    for point in model.objects.filter(person=merged):
        stays = kept.setdefault(_same_as(point), point)
        if stays is not point:
            repeated.append((point, stays))
    return repeated


def _links() -> list[models.ForeignObjectRel]:
    """Every relation that points to a person and whose rows must move, hidden reverse names included (so no row is
    lost to a cascade)."""
    return [
        rel
        for rel in Person._meta.get_fields(include_hidden=True)
        if isinstance(rel, models.ForeignObjectRel)
        and not rel.many_to_many
        and not history.is_event_model(rel.related_model)
        and not issubclass(rel.related_model, _SKIP)
    ]


def _pick_values(survivor: Person, merged: Person, take: set[str]) -> list[str]:
    unknown = {name for name in take if name not in CHOOSABLE and not name.startswith("custom.")}
    if unknown:
        raise ValueError(f"Not a field staff choose: {', '.join(sorted(unknown))}")
    taken = []
    for name in CHOOSABLE:
        mine, theirs = getattr(survivor, name), getattr(merged, name)
        if theirs not in (None, "") and (name in take or mine in (None, "")) and theirs != mine:
            setattr(survivor, name, theirs)
            taken.append(name)
    custom = dict(survivor.custom)
    for key, value in merged.custom.items():
        if (f"custom.{key}" in take or key not in custom) and custom.get(key) != value:
            custom[key] = value
            taken.append(f"custom.{key}")
    survivor.custom = custom
    return taken


def _clear_clashes(survivor: Person, merged: Person) -> None:
    """Rows that would break a one-per-person rule once moved lose their flag: the survivor's own win."""
    for rel in _links():
        model = rel.related_model
        if issubclass(model, ContactPoint):
            preferred = model.objects.filter(person=survivor, is_preferred=True).values("type")
            model.objects.filter(person=merged, is_preferred=True, type__in=preferred).update(is_preferred=False)
    if Relationship.objects.filter(person=survivor, is_primary=True, end_date__isnull=True).exists():
        Relationship.objects.filter(person=merged, is_primary=True, end_date__isnull=True).update(is_primary=False)


def _drop_repeats(survivor: Person, merged: Person) -> list[dict[str, str]]:
    """Delete the merged person's contact points the survivor already has; what was dropped, without the values."""
    dropped = []
    for model in CONTACT_MODELS:
        for point, stays in repeated_contact_points(model, survivor, merged):
            opt_outs = [name for name in _OPT_OUTS if getattr(point, name, False) and not getattr(stays, name)]
            if opt_outs:
                for name in opt_outs:
                    setattr(stays, name, True)
                stays.save(update_fields=[*opt_outs, "updated_at"])
            for rel in model._meta.get_fields(include_hidden=True):
                if isinstance(rel, models.ForeignObjectRel) and not history.is_event_model(rel.related_model):
                    rel.related_model.objects.filter(**{rel.field.name: point}).update(**{rel.field.name: stays})
            dropped.append({"kind": str(model.KIND), "uuid": str(point.uuid), "kept": str(stays.uuid)})
            point.delete()
    return dropped


def _move_rows(survivor: Person, merged: Person) -> None:
    for rel in _links():
        model, field = rel.related_model, rel.field.name
        both = rel.one_to_one and model.objects.filter(**{field: survivor}).exists()
        if both and model.objects.filter(**{field: merged}).exists():
            raise ValidationError(
                _("Both people have a %(record)s; remove one before merging.") % {"record": model._meta.verbose_name}
            )
        model.objects.filter(**{field: merged}).update(**{field: survivor})


def merge_people(survivor: Person, merged: Person, *, by: Subject, take: Iterable[str] = ()) -> PersonMerge:
    """Merge ``merged`` into ``survivor`` (see the module docstring). Raises ``PermissionDenied`` without the merge
    permission and ``ValidationError`` when the merge cannot be done as asked."""
    if not permissions.can(by, PERMISSION):
        raise PermissionDenied(PERMISSION)
    if survivor.pk is None or merged.pk is None or survivor.pk == merged.pk:
        raise ValidationError(_("Choose two different people to merge."))
    user = by.user if by.user is not None and by.user.is_authenticated else None
    ids = {"merge_into": survivor.pk, "merge_from": merged.pk, "merged_by": user.pk if user else None}
    with transaction.atomic(), history.context(**ids):
        locked = {p.pk: p for p in Person.objects.select_for_update().filter(pk__in=[survivor.pk, merged.pk])}
        if len(locked) != 2:
            raise ValidationError(_("One of these people no longer exists."))
        survivor, merged = locked[survivor.pk], locked[merged.pk]
        if survivor.account_id and merged.account_id:
            raise ValidationError(_("Both people have a login; remove one before merging."))
        person_merging.send(sender=Person, survivor=survivor, merged=merged)

        taken = _pick_values(survivor, merged, set(take))
        account = merged.account_id
        DuplicatePair.objects.filter(models.Q(person_a=merged) | models.Q(person_b=merged)).delete()
        _clear_clashes(survivor, merged)
        dropped = _drop_repeats(survivor, merged)
        _move_rows(survivor, merged)
        merged_pk, merged_uuid = merged.pk, merged.uuid
        merged.delete()  # frees the member number and the login for the survivor

        if account and not survivor.account_id:
            survivor.account_id = account
            taken.append("account")
        survivor.full_clean()
        survivor.save()
        merge = PersonMerge.objects.create(
            survivor=survivor,
            merged_uuid=merged_uuid,
            merged_pk=merged_pk,
            taken=taken,
            dropped=dropped,
            merged_by=user,
        )
        person_merged.send(sender=Person, survivor=survivor, merge=merge, merged_pk=merged_pk)
    return merge


def resolve_person(value: uuid.UUID | str) -> Person | None:
    """The person with this UUID, or the survivor it was merged into; ``None`` if neither."""
    try:
        value = uuid.UUID(str(value))
    except ValueError:
        return None
    person = Person.objects.filter(uuid=value).first()
    if person is None:
        merge = PersonMerge.objects.select_related("survivor").filter(merged_uuid=value).first()
        person = merge.survivor if merge else None
    return person


def history_of(person: Person) -> models.QuerySet:
    """The person's change history together with that of everyone merged into them, newest first."""
    return history.events_for(person, former_pks=person.merges.values_list("merged_pk", flat=True))
