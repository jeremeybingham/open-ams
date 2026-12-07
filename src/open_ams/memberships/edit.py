# SPDX-License-Identifier: AGPL-3.0-or-later
"""Adding memberships and terms by hand, and correcting a term's dates (#182, D-0196, D-0198).

Staff screens and the API write through here, so the same checks hold whoever acts:

- **Actions:** ``memberships.add_membership`` to add a membership, ``memberships.add_membershipterm`` to add a term
  (a membership added with its first term needs both), ``memberships.change_membershipterm`` to correct a term.
- **Records:** the holder (person or organization), the association and the membership must be among the rows the
  subject's scopes allow; otherwise ``PermissionDenied``.
- **Fields:** the membership's type, status and join date, and the term's dates, how it was granted and its note,
  must be fields the subject may edit (D-0106); otherwise ``FieldNotEditable``. The association goes with the type.
- **Starting status:** a membership is added in applied, provisional or active (D-0036); every later move goes
  through the lifecycle service. One added in applied gets no term: its first term comes when it is admitted.
- **Eligibility** (D-0034): adding a provisional or active membership, and a join or renewal term, runs the type's
  checks. A failure raises ``NotEligible`` with the reasons unless a note is given: the note says why staff went
  ahead and is kept on the term. The layers' validators (``registry.register_validator``) always apply.
- **Terms** (D-0037): a term added by hand records how it was granted (joined, renewed, reinstated, entered by staff);
  its dates default to the type's term rule. A term's dates are corrected only while nothing links to the term (an
  invoice, later): ``in_use`` names what does.

- **Ended terms** (D-0208): staff may save a provisional or active membership whose latest term and grace period are
  over; ``lapses_on`` tells the screens what the daily job will then do, so they can say so before saving.

Dues and payment for a renewal come with billing (v0.4); a renewal here records the term only.
"""

import contextlib
import datetime
from collections.abc import Iterable, Iterator

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import models, transaction
from django.utils.translation import gettext as _

from open_ams import history
from open_ams.memberships.applications import OPEN_OR_HELD
from open_ams.memberships.models import (
    HOLDING,
    Membership,
    MembershipTerm,
    MembershipType,
    Status,
    association_today,
    default_association,
)
from open_ams.memberships.terms import NotEligible, eligibility, grant_term, next_term_dates
from open_ams.people.edit import FieldNotEditable
from open_ams.people.models import Organization, Person
from open_ams.permissions import Subject, can, can_edit, scoped

STARTING = (Status.APPLIED, Status.PROVISIONAL, Status.ACTIVE)
# Not admitted (yet, or ever): such a membership has no terms.
NOT_ADMITTED = (Status.APPLIED, Status.REJECTED, Status.WITHDRAWN)
# How a term added by hand may be granted; "imported" is the importer's.
BY_HAND = (
    MembershipTerm.Granted.JOIN,
    MembershipTerm.Granted.RENEWAL,
    MembershipTerm.Granted.REINSTATEMENT,
    MembershipTerm.Granted.STAFF,
)
CHECKED = (MembershipTerm.Granted.JOIN, MembershipTerm.Granted.RENEWAL)
TERM_FIELDS = ("start_date", "end_date", "granted")
# A membership with a term in one of these states is renewed; a lapsed or ended one is reinstated instead.
RENEWABLE = (Status.PROVISIONAL, Status.ACTIVE, Status.SUSPENDED)

__all__ = ["NotEligible", "add_term", "change_term", "create_membership", "in_use", "lapses_on"]


# --- checks ---


def _require(by: Subject, *permissions: str) -> None:
    for permission in permissions:
        if not can(by, permission):
            raise PermissionDenied(permission)


def _in_scope(by: Subject, source: str, record: models.Model) -> None:
    if record.pk is None or not scoped(by, source, type(record).objects.filter(pk=record.pk)).exists():
        raise PermissionDenied(source)


def _check_fields(by: Subject, source: str, names: Iterable[str]) -> None:
    refused = [name for name in names if not can_edit(by, source, name)]
    if refused:
        raise FieldNotEditable(refused)


def _term_fields(note: str) -> tuple[str, ...]:
    return (*TERM_FIELDS, "note") if note else TERM_FIELDS


@contextlib.contextmanager
def _writing(by: Subject) -> Iterator[None]:
    """One transaction; an API client's id goes into the change history (no personal data, D-0099)."""
    client = getattr(by.client, "pk", None)
    with transaction.atomic(), history.context(api_client=client) if client else contextlib.nullcontext():
        yield


def _eligible(membership_type: MembershipType, holder: Person | Organization, on: datetime.date, note: str) -> None:
    """Raise ``NotEligible`` when the holder fails a check and no note says why staff go ahead."""
    reasons = eligibility(membership_type, holder, on)
    if reasons and not note.strip():
        raise NotEligible(reasons)


# --- memberships ---


def create_membership(
    holder: Person | Organization,
    membership_type: MembershipType,
    *,
    by: Subject,
    joined_on: datetime.date,
    status: str = Status.ACTIVE,
    association: Organization | None = None,
    first_term: bool = True,
    term_end: datetime.date | None = None,
    note: str = "",
) -> Membership:
    """Add a membership in a starting status; a provisional or active one gets its first term (unless
    ``first_term`` is off), from the join date to ``term_end`` or the end the type's rule gives."""
    note = note.strip()
    with_term = first_term and status != Status.APPLIED
    _require(by, "memberships.add_membership", *(("memberships.add_membershipterm",) if with_term else ()))
    _in_scope(by, "people" if isinstance(holder, Person) else "organizations", holder)
    if association is not None:
        _in_scope(by, "organizations", association)
    _check_fields(by, "memberships", ("type", "status", "joined_on"))
    if with_term:
        _check_fields(by, "membership_terms", _term_fields(note))
    if status not in STARTING:
        raise ValidationError({"status": _("A membership starts as applied, provisional or active.")})
    if not membership_type.active:
        raise ValidationError({"type": _("This membership type takes no new memberships.")})
    association = association or default_association()
    owner = {"person": holder} if isinstance(holder, Person) else {"organization": holder}
    held = Membership.objects.filter(**owner, type=membership_type, association=association, status__in=OPEN_OR_HELD)
    if held.exists():
        raise ValidationError({"type": _("This membership is already held or applied for.")})
    if status != Status.APPLIED:
        _eligible(membership_type, holder, joined_on, note)
    membership = Membership(**owner, type=membership_type, association=association, status=status, joined_on=joined_on)
    with _writing(by):
        membership.full_clean()
        membership.save()
        if with_term:
            grant_term(membership, MembershipTerm.Granted.JOIN, start=joined_on, end=term_end, check=False, note=note)
    return membership


# --- terms ---


def lapses_on(membership_type: MembershipType, status: str, latest_end: datetime.date) -> datetime.date | None:
    """The day the daily job will date a lapse from, for a membership saved in ``status`` whose latest term ends on
    ``latest_end``; ``None`` while the term or its grace period still runs, or the status is not one the job moves."""
    last_day = latest_end + datetime.timedelta(days=membership_type.grace_days)
    if status not in HOLDING or last_day >= association_today():
        return None
    return last_day + datetime.timedelta(days=1)


def add_term(
    membership: Membership,
    *,
    by: Subject,
    granted: str = MembershipTerm.Granted.RENEWAL,
    start: datetime.date | None = None,
    end: datetime.date | None = None,
    note: str = "",
) -> MembershipTerm:
    """Add a term by hand: the next one (from the day after the latest term) unless ``start`` is given, to ``end`` or
    the end the type's rule gives. A join or renewal runs the eligibility checks on its first day."""
    note = note.strip()
    _require(by, "memberships.add_membershipterm")
    _in_scope(by, "memberships", membership)
    _check_fields(by, "membership_terms", _term_fields(note))
    if granted not in BY_HAND:
        raise ValidationError({"granted": _("Choose how the term was granted.")})
    if membership.status in NOT_ADMITTED:
        raise ValidationError(_("A membership that was not admitted has no terms."))
    first_day = start or next_term_dates(membership)[0]
    if granted in CHECKED:
        _eligible(membership.type, membership.holder, first_day, note)
    with _writing(by):
        return grant_term(membership, granted, start=first_day, end=end, check=False, note=note)


def in_use(term: MembershipTerm) -> list[str]:
    """What links to the term (an invoice, later), by kind of record; its dates stay as they are while any does."""
    found = []
    for relation in MembershipTerm._meta.related_objects:
        if relation.field.name == "pgh_obj":  # the term's own change history
            continue
        if relation.related_model._default_manager.filter(**{relation.field.name: term}).exists():
            found.append(str(relation.related_model._meta.verbose_name_plural))
    return found


def change_term(
    term: MembershipTerm,
    *,
    by: Subject,
    start_date: datetime.date | None = None,
    end_date: datetime.date | None = None,
    note: str | None = None,
) -> MembershipTerm:
    """Correct a term's dates (and its note); the others keep their value."""
    _require(by, "memberships.change_membershipterm")
    _in_scope(by, "membership_terms", term)
    names = [n for n, v in (("start_date", start_date), ("end_date", end_date), ("note", note)) if v is not None]
    _check_fields(by, "membership_terms", names)
    if (start_date or end_date) and (used := in_use(term)):
        raise ValidationError(
            _("The dates cannot change: the term is linked to %(records)s.") % {"records": ", ".join(used)}
        )
    if start_date is not None:
        term.start_date = start_date
    if end_date is not None:
        term.end_date = end_date
    if note is not None:
        term.note = note.strip()
    with _writing(by):
        term.full_clean()
        term.save()
    return term


def today() -> datetime.date:
    return association_today()
