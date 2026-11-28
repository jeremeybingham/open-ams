# SPDX-License-Identifier: AGPL-3.0-or-later
"""Membership batches (D-0041): a prepared set of status moves that staff review and confirm before anything happens.

``prepare_batch`` is what a job (a requirement's sanction date, #74) or a staff screen calls: one kind of move (to a
status, with a reason and a day it takes effect) for many memberships. Memberships that cannot make the move today are
left out. Staff take memberships out (``included``) and then ``confirm_batch`` (a person, with the confirm
permission) or ``cancel_batch``. Confirming runs each move through the lifecycle service; a move no longer allowed is
recorded on its item, not raised.
"""

import datetime
import logging
from collections.abc import Iterable

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from open_ams.memberships import lifecycle
from open_ams.memberships.models import Membership, MembershipBatch, MembershipBatchItem, MoveSource, StatusReason

log = logging.getLogger(__name__)


def prepare_batch(
    *,
    title: str,
    to_status: str,
    reason: StatusReason | str,
    effective_on: datetime.date,
    memberships: Iterable[Membership],
    note: str = "",
    by=None,
    source: str = MoveSource.STAFF,
) -> MembershipBatch:
    """Make a batch waiting for review with every membership that may move to ``to_status`` now."""
    reason = lifecycle.reason_for(reason)
    with transaction.atomic():
        batch = MembershipBatch.objects.create(
            title=title,
            to_status=to_status,
            reason=reason,
            effective_on=effective_on,
            note=note,
            source=source,
            created_by=by,
        )
        items = [
            MembershipBatchItem(batch=batch, membership=m)
            for m in memberships
            if to_status in lifecycle.ALLOWED[m.status]
        ]
        MembershipBatchItem.objects.bulk_create(items)
    log.info("membership batch prepared", extra={"fields": {"batch": batch.pk, "items": len(items)}})
    return batch


def _decide(batch: MembershipBatch, state: str, by) -> MembershipBatch:
    locked = MembershipBatch.objects.select_for_update().get(pk=batch.pk)
    if locked.state != MembershipBatch.State.PREPARED:
        raise ValidationError(_("This batch has already been confirmed or cancelled."))
    if by is None or not by.pk:
        raise ValidationError(_("A person confirms or cancels a batch."))
    locked.state, locked.decided_by, locked.decided_at = state, by, timezone.now()
    locked.save(update_fields=["state", "decided_by", "decided_at"])
    return locked


def confirm_batch(batch: MembershipBatch, *, by) -> dict[str, int]:
    """Confirm the batch and make its moves (applied now, or scheduled for its day). Returns the counts."""
    counts = {"moved": 0, "skipped": 0, "left_out": 0}
    with transaction.atomic():
        batch = _decide(batch, MembershipBatch.State.CONFIRMED, by)
        for item in batch.items.select_related("membership").order_by("pk"):
            if not item.included:
                counts["left_out"] += 1
                continue
            try:
                with transaction.atomic():
                    item.change = lifecycle.move(
                        item.membership,
                        batch.to_status,
                        reason=batch.reason,
                        effective_on=batch.effective_on,
                        note=batch.note,
                        by=by,
                        source=MoveSource.BATCH,
                        batch=batch,
                    )
            except ValidationError as error:
                item.skipped = " ".join(error.messages)[:200]
                counts["skipped"] += 1
            else:
                counts["moved"] += 1
            item.save(update_fields=["change", "skipped"])
    log.info("membership batch confirmed", extra={"fields": {"batch": batch.pk, **counts}})
    return counts


def cancel_batch(batch: MembershipBatch, *, by) -> None:
    with transaction.atomic():
        _decide(batch, MembershipBatch.State.CANCELLED, by)
    log.info("membership batch cancelled", extra={"fields": {"batch": batch.pk}})
