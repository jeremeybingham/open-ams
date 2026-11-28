# SPDX-License-Identifier: AGPL-3.0-or-later
"""The requirements module's work queue sources (D-0069, D-0163): evidence members submitted that waits for staff to
approve or reject it (D-0166), and overdue requirements (D-0039, D-0167), read from the stored status. Titles name the
kind or the rule and the person's record number, never a name or the course."""

import datetime

from django.urls import reverse
from django.utils.translation import gettext_lazy as _

from open_ams.attention import Item, QueueSource, register_source
from open_ams.permissions import Subject, scoped
from open_ams.requirements.models import Evidence, EvidenceStatus, RequirementState, RequirementStatus


def _pending(subject: Subject):
    waiting = Evidence.objects.filter(status=EvidenceStatus.PENDING).select_related("kind")
    for evidence in scoped(subject, "evidence", waiting).order_by("created_at", "pk"):
        yield Item(
            key=str(evidence.pk),
            title=_("%(kind)s evidence, person %(person)s")
            % {"kind": evidence.kind.label, "person": evidence.person_id},
            since=evidence.created_at,
            url=reverse("open_ams_requirements:evidence", args=[evidence.pk]),
            detail=_("%(hours)s hours") % {"hours": evidence.hours},
        )


register_source(
    QueueSource("pending_evidence", _("Evidence to approve"), "requirements.decide_evidence", _pending, order=110)
)


def _overdue(subject: Subject):
    late = RequirementStatus.objects.filter(state=RequirementState.OVERDUE).select_related("rule")
    for row in scoped(subject, "requirement_statuses", late).order_by("deadline", "pk"):
        yield Item(
            key=str(row.pk),
            title=_("%(rule)s overdue, person %(person)s") % {"rule": row.rule.label, "person": row.person_id},
            since=datetime.datetime.combine(row.deadline + datetime.timedelta(days=1), datetime.time(), datetime.UTC),
            url=reverse("open_ams_people:member", args=[row.person_id]),
            detail=_("deadline %(deadline)s") % {"deadline": row.deadline.isoformat()},
        )


register_source(
    QueueSource(
        "overdue_requirements", _("Overdue requirements"), "requirements.add_requirementexemption", _overdue,
        order=120,
    )
)  # fmt: skip
