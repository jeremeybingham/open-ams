# SPDX-License-Identifier: AGPL-3.0-or-later
"""Matching rules that flag likely duplicate people (D-0030, D-0135). Nothing is merged here: staff decide.

Rules (``OPEN_AMS_DUPLICATE_RULES``): ``name`` (trigram similarity of given and family name at or above
``OPEN_AMS_DUPLICATE_NAME_SIMILARITY``, with ``pg_trgm``), ``email`` (the same address, any case) and ``phone`` (the
same digits, at least seven). A layer can match on its own numbers (a licence or NRDS number) by calling
``flag_pairs`` with what it found.

``flag_duplicates()`` checks everyone (the nightly job); ``flag_duplicates(person)`` checks one person (imports and
new records). Existing open pairs get any new reasons; dismissed pairs stay dismissed. Staff merge a pair with
``merge.merge_people`` or dismiss it with ``dismiss_pair``.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.db import connection, transaction
from django.utils import timezone

from open_ams import permissions
from open_ams.people.models import DuplicatePair, EmailAddress, Person, Phone
from open_ams.permissions import Subject

# The name the trigram index is built on (migration 0003); the query must use the same expression to use it.
_NAME = "lower({t}.given_name || ' ' || {t}.family_name)"
_MIN_PHONE_DIGITS = 7


@dataclass
class Match:
    """Why two people look like one person. ``a`` < ``b`` (person keys)."""

    a: int
    b: int
    similar_name: bool = False
    same_email: bool = False
    same_phone: bool = False
    name_similarity: Decimal | None = None


def _pairing(person: Person | None) -> tuple[str, list]:
    """The join condition between ``x`` and ``y`` rows: every pair once, or every pair that includes ``person``."""
    if person is None:
        return "x.person_id < y.person_id", []
    return "x.person_id = %s AND y.person_id <> x.person_id", [person.pk]


def _rows(sql: str, params: list) -> list[tuple]:
    with connection.cursor() as cursor:
        cursor.execute(sql, params)
        return cursor.fetchall()


def _name_pairs(person: Person | None) -> list[tuple]:
    table = Person._meta.db_table
    condition, params = _pairing(person)
    condition = condition.replace("person_id", "id")
    with transaction.atomic():
        _rows("SELECT set_config('pg_trgm.similarity_threshold', %s, true)", [str(settings.DUPLICATE_NAME_SIMILARITY)])
        return _rows(
            f"SELECT x.id, y.id, similarity({_NAME.format(t='x')}, {_NAME.format(t='y')}) "
            f"FROM {table} x JOIN {table} y ON {_NAME.format(t='x')} %% {_NAME.format(t='y')} WHERE {condition}",
            params,
        )


def _email_pairs(person: Person | None) -> list[tuple]:
    table = EmailAddress._meta.db_table
    condition, params = _pairing(person)
    return _rows(
        f"SELECT DISTINCT x.person_id, y.person_id FROM {table} x JOIN {table} y "
        f"ON lower(x.email) = lower(y.email) WHERE {condition}",
        params,
    )


def _phone_pairs(person: Person | None) -> list[tuple]:
    table = Phone._meta.db_table
    digits = "regexp_replace({t}.number, '[^0-9]', '', 'g')"
    condition, params = _pairing(person)
    return _rows(
        f"SELECT DISTINCT x.person_id, y.person_id FROM {table} x JOIN {table} y "
        f"ON {digits.format(t='x')} = {digits.format(t='y')} "
        f"WHERE {condition} AND length({digits.format(t='x')}) >= {_MIN_PHONE_DIGITS}",
        params,
    )


def find_duplicates(person: Person | None = None) -> list[Match]:
    """The pairs the configured rules find: all of them, or those that include ``person``."""
    found: dict[tuple[int, int], Match] = {}

    def match(x: int, y: int) -> Match:
        a, b = min(x, y), max(x, y)
        return found.setdefault((a, b), Match(a, b))

    rules = settings.DUPLICATE_RULES
    if "name" in rules:
        for x, y, score in _name_pairs(person):
            m = match(x, y)
            m.similar_name, m.name_similarity = True, Decimal(str(round(float(score), 3)))
    if "email" in rules:
        for x, y in _email_pairs(person):
            match(x, y).same_email = True
    if "phone" in rules:
        for x, y in _phone_pairs(person):
            match(x, y).same_phone = True
    return sorted(found.values(), key=lambda m: (m.a, m.b))


_REASONS = ("similar_name", "same_email", "same_phone")


def flag_pairs(matches: Iterable[Match]) -> int:
    """Record ``matches`` as pairs for staff: new pairs are added, open ones get any new reasons, dismissed ones are
    left alone. Returns how many pairs are new."""
    matches = list(matches)
    if not matches:
        return 0
    with transaction.atomic():
        keys = {(m.a, m.b) for m in matches}
        existing = {
            (p.person_a_id, p.person_b_id): p
            for p in DuplicatePair.objects.select_for_update().filter(
                person_a__in={a for a, _ in keys}, person_b__in={b for _, b in keys}
            )
            if (p.person_a_id, p.person_b_id) in keys
        }
        new, changed = [], []
        for m in matches:
            pair = existing.get((m.a, m.b))
            if pair is None:
                new.append(
                    DuplicatePair(
                        person_a_id=m.a,
                        person_b_id=m.b,
                        name_similarity=m.name_similarity,
                        **{r: getattr(m, r) for r in _REASONS},
                    )
                )
            elif pair.status == DuplicatePair.Status.OPEN:
                for reason in _REASONS:
                    setattr(pair, reason, getattr(pair, reason) or getattr(m, reason))
                if m.name_similarity is not None:
                    pair.name_similarity = m.name_similarity
                changed.append(pair)
        DuplicatePair.objects.bulk_create(new, ignore_conflicts=True)
        DuplicatePair.objects.bulk_update(changed, [*_REASONS, "name_similarity"])
    return len(new)


def flag_duplicates(person: Person | None = None) -> int:
    """Run the rules (for everyone, or for ``person``) and record what they find. Returns how many pairs are new."""
    return flag_pairs(find_duplicates(person))


def dismiss_pair(pair: DuplicatePair, *, by: Subject) -> None:
    """Mark ``pair`` as not duplicates; the rules will not flag it again."""
    if not permissions.can(by, "people.change_duplicatepair"):
        raise PermissionDenied("people.change_duplicatepair")
    pair.status = DuplicatePair.Status.DISMISSED
    pair.decided_at = timezone.now()
    pair.decided_by = by.user if by.user is not None and by.user.is_authenticated else None
    pair.save(update_fields=["status", "decided_at", "decided_by"])
