# SPDX-License-Identifier: AGPL-3.0-or-later
"""The memberships' work queue sources (D-0069, D-0163): membership batches waiting for staff to confirm or cancel
them (D-0041), and membership applications waiting for a decision (D-0038). Titles name the move or the type and the
person's record number, never a name."""

from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from django.utils.translation import ngettext

from open_ams.attention import Item, QueueSource, register_source
from open_ams.memberships.models import Application, MembershipBatch, Status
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


def _applications(subject: Subject):
    waiting = Application.objects.filter(membership__status=Status.APPLIED).select_related("type")
    for application in scoped(subject, "membership_applications", waiting).order_by("submitted_at", "pk"):
        failed = len(application.failed_checks)
        yield Item(
            key=str(application.pk),
            title=_("%(type)s application, person %(person)s")
            % {"type": application.type.label, "person": application.person_id},
            since=application.submitted_at,
            url=reverse("open_ams_memberships:application", args=[application.pk]),
            detail=ngettext("%(count)d check failed", "%(count)d checks failed", failed) % {"count": failed}
            if failed
            else "",
        )


register_source(
    QueueSource(
        "membership_batches",
        _("Membership batches to review"),
        "memberships.confirm_membershipbatch",
        _batches,
        order=100,
    ),
    QueueSource(
        "membership_applications",
        _("Membership applications to decide"),
        "memberships.decide_application",
        _applications,
        order=90,
    ),
)
