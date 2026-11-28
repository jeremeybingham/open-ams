# SPDX-License-Identifier: AGPL-3.0-or-later
"""The one lifecycle service (D-0036, D-0041): every status move of a membership goes through ``move``, whoever makes
it (staff, a scheduled job, an import, a layer).

- ``ALLOWED`` is the table of moves. A move back to active is a reinstatement on its effective day, not a state.
- ``move`` checks the move, writes a ``StatusChange`` row (from, to, reason, note, who, effective day) and applies it
  at once when its day has come; a move dated ahead stays scheduled and ``apply_due`` (a daily job) applies it.
- Suspensions and terminations need a person: a confirmed batch (``batches.confirm_batch``) or one staff member's own
  move (``source=MoveSource.STAFF`` with ``by``). Jobs, imports and layers prepare a batch instead (D-0041).
- A move to an ending state (rejected, withdrawn, lapsed, terminated, resigned, deceased) sets the membership's end
  date to the effective day; a move back to applied, provisional or active clears it.
- Every applied move sends ``signals.status_changed`` (D-0025).
- ``lapse_after_grace`` is the grace job (D-0037): it moves to lapsed every membership whose grace period is over.
  Renewal due is not stored: it is read from the latest term and the type's grace period (``Membership.renewal_due``).

Log lines carry ids and counts only (D-0099).
"""

import datetime
import logging

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import DateField, ExpressionWrapper, F
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from open_ams.history import context
from open_ams.memberships.models import (
    HOLDING,
    Membership,
    MembershipBatch,
    MoveSource,
    StatusChange,
    StatusReason,
    association_today,
)
from open_ams.memberships.models import Status as S
from open_ams.memberships.signals import status_changed

log = logging.getLogger(__name__)
ONE_DAY = datetime.timedelta(days=1)

_ENDED_BY_ASSOCIATION_OR_MEMBER = frozenset({S.ACTIVE, S.DECEASED})
ALLOWED: dict[str, frozenset[str]] = {
    S.APPLIED: frozenset({S.REJECTED, S.WITHDRAWN, S.PROVISIONAL, S.ACTIVE}),
    S.REJECTED: frozenset({S.APPLIED}),
    S.WITHDRAWN: frozenset({S.APPLIED}),
    S.PROVISIONAL: frozenset({S.ACTIVE, S.WITHDRAWN, S.SUSPENDED, S.LAPSED, S.TERMINATED, S.RESIGNED, S.DECEASED}),
    S.ACTIVE: frozenset({S.SUSPENDED, S.LAPSED, S.TERMINATED, S.RESIGNED, S.DECEASED}),
    S.SUSPENDED: frozenset({S.ACTIVE, S.LAPSED, S.TERMINATED, S.RESIGNED, S.DECEASED}),
    S.LAPSED: _ENDED_BY_ASSOCIATION_OR_MEMBER,
    S.TERMINATED: _ENDED_BY_ASSOCIATION_OR_MEMBER,
    S.RESIGNED: _ENDED_BY_ASSOCIATION_OR_MEMBER,
    S.DECEASED: frozenset(),
}
ENDING = frozenset({S.REJECTED, S.WITHDRAWN, S.LAPSED, S.TERMINATED, S.RESIGNED, S.DECEASED})
NEEDS_PERSON = frozenset({S.SUSPENDED, S.TERMINATED})
GRACE_ENDED = "grace_ended"


class MoveNotAllowed(ValidationError):
    """The move is not in the table, or needs a person (a confirmed batch or staff) and has none."""


def allowed_moves(status: str) -> frozenset[str]:
    return ALLOWED[status]


def reason_for(reason: StatusReason | str) -> StatusReason:
    if isinstance(reason, StatusReason):
        return reason
    found = StatusReason.objects.filter(code=reason).first()
    if found is None:
        raise ValidationError({"reason": _("There is no status change reason with this code.")})
    return found


def check_move(current: str, to: str, *, source: str, by=None, batch: MembershipBatch | None = None) -> None:
    """Raise ``MoveNotAllowed`` unless a membership in ``current`` may move to ``to`` this way."""
    if to not in ALLOWED[current]:
        raise MoveNotAllowed(
            _("A membership cannot move from %(from)s to %(to)s.") % {"from": S(current).label, "to": S(to).label}
        )
    if to in NEEDS_PERSON:
        by_staff = source == MoveSource.STAFF and by is not None
        by_batch = source == MoveSource.BATCH and batch is not None and batch.state == MembershipBatch.State.CONFIRMED
        if not (by_staff or by_batch):
            raise MoveNotAllowed(_("A suspension or termination needs a confirmed batch or a staff member's move."))


def move(
    membership: Membership,
    to: str,
    *,
    reason: StatusReason | str,
    effective_on: datetime.date | None = None,
    note: str = "",
    by=None,
    source: str = MoveSource.STAFF,
    batch: MembershipBatch | None = None,
    today: datetime.date | None = None,
) -> StatusChange:
    """Move ``membership`` to ``to`` on ``effective_on`` (default today) and return the status change.

    Applied at once when the day has come, scheduled otherwise. Raises ``MoveNotAllowed`` or ``ValidationError``.
    """
    today = today or association_today()
    effective_on = effective_on or today
    reason = reason_for(reason)
    with transaction.atomic():
        locked = Membership.objects.select_for_update().get(pk=membership.pk)
        check_move(locked.status, to, source=source, by=by, batch=batch)
        if effective_on < locked.joined_on:
            raise ValidationError({"effective_on": _("A move cannot take effect before the membership's join date.")})
        change = StatusChange.objects.create(
            membership=locked,
            from_status=locked.status,
            to_status=to,
            reason=reason,
            note=note,
            effective_on=effective_on,
            source=source,
            batch=batch,
            created_by=by if by is not None and by.pk else None,
        )
        if effective_on <= today:
            _apply(locked, change)
            membership.refresh_from_db(fields=["status", "ended_on", "updated_at"])
    return change


def _apply(membership: Membership, change: StatusChange) -> None:
    """Apply a change to a locked membership: the caller holds the transaction and has checked the move."""
    change.from_status = membership.status
    membership.status = change.to_status
    if change.to_status in ENDING:
        membership.ended_on = change.effective_on
    else:
        membership.ended_on = None
    with context(status_change=change.pk):
        membership.save(update_fields=["status", "ended_on", "updated_at"])
        change.state = StatusChange.State.APPLIED
        change.applied_at = timezone.now()
        change.save(update_fields=["from_status", "state", "applied_at"])
    status_changed.send(sender=Membership, membership=membership, change=change)


def cancel(change: StatusChange, *, note: str = "") -> None:
    """Cancel a scheduled move."""
    if change.state != StatusChange.State.SCHEDULED:
        raise ValidationError(_("Only a scheduled move can be cancelled."))
    change.state = StatusChange.State.CANCELLED
    change.cancelled_at = timezone.now()
    change.cancel_note = note[:200]
    change.save(update_fields=["state", "cancelled_at", "cancel_note"])


def apply_due(today: datetime.date | None = None) -> dict[str, int]:
    """Apply every scheduled move whose day has come, oldest first. A move no longer allowed (the membership moved
    meanwhile) is cancelled with the reason. Returns the counts."""
    today = today or association_today()
    counts = {"applied": 0, "cancelled": 0}
    due = StatusChange.objects.filter(state=StatusChange.State.SCHEDULED, effective_on__lte=today)
    for change_id in due.order_by("effective_on", "pk").values_list("pk", flat=True):
        with transaction.atomic():
            change = (
                StatusChange.objects.select_for_update(of=("self",))
                .select_related("batch")
                .filter(pk=change_id, state=StatusChange.State.SCHEDULED)
                .first()
            )
            if change is None:
                continue
            membership = Membership.objects.select_for_update().get(pk=change.membership_id)
            try:
                check_move(
                    membership.status,
                    change.to_status,
                    source=change.source,
                    by=change.created_by,
                    batch=change.batch,
                )
            except MoveNotAllowed as error:
                cancel(change, note=" ".join(error.messages))
                counts["cancelled"] += 1
                continue
            _apply(membership, change)
            counts["applied"] += 1
    log.info("scheduled status moves applied", extra={"fields": counts})
    return counts


def lapse_after_grace(today: datetime.date | None = None) -> int:
    """Move to lapsed every active or provisional membership whose latest term and grace period are over (D-0037),
    effective the day after its grace ends. Memberships with a move already scheduled are left alone."""
    today = today or association_today()
    reason = reason_for(GRACE_ENDED)
    grace_ends = ExpressionWrapper(F("term_end") + F("type__grace_days"), output_field=DateField())
    over = (
        Membership.objects.with_term_end()
        .filter(status__in=HOLDING, term_end__isnull=False)
        .alias(grace_ends=grace_ends)
        .filter(grace_ends__lt=today)
        .exclude(status_changes__state=StatusChange.State.SCHEDULED)
        .annotate(lapses_on=grace_ends)
    )
    lapsed = 0
    for membership in over.order_by("pk").iterator():
        move(
            membership,
            S.LAPSED,
            reason=reason,
            effective_on=membership.lapses_on + ONE_DAY,
            source=MoveSource.JOB,
            today=today,
        )
        lapsed += 1
    log.info("memberships lapsed after grace", extra={"fields": {"lapsed": lapsed}})
    return lapsed
