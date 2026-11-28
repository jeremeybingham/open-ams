# SPDX-License-Identifier: AGPL-3.0-or-later
"""The memberships' work queue source (D-0069, D-0041): membership batches waiting for staff to confirm or cancel
them. Batch titles name the move, not the members."""

from django.urls import reverse
from django.utils.translation import gettext_lazy as _

from open_ams.attention import Item, QueueSource, register_source
from open_ams.memberships.models import MembershipBatch
from open_ams.permissions import Subject, scoped


def _batches(subject: Subject):
    waiting = MembershipBatch.objects.filter(state=MembershipBatch.State.PREPARED)
    for batch in scoped(subject, "membership_batches", waiting).order_by("created_at", "pk"):
        yield Item(
            key=str(batch.pk),
            title=batch.title,
            since=batch.created_at,
            url=reverse("open_ams_memberships:batch", args=[batch.pk]),
            detail=_("Takes effect %(date)s") % {"date": batch.effective_on.isoformat()},
        )


register_source(
    QueueSource(
        "membership_batches",
        _("Membership batches to review"),
        "memberships.confirm_membershipbatch",
        _batches,
        order=100,
    )
)
