# SPDX-License-Identifier: AGPL-3.0-or-later
"""The requirements module's work queue source (D-0069, D-0163, D-0166): evidence members submitted that waits for
staff to approve or reject it. Titles name the kind and the person's record number, never a name or the course."""

from django.urls import reverse
from django.utils.translation import gettext_lazy as _

from open_ams.attention import Item, QueueSource, register_source
from open_ams.permissions import Subject, scoped
from open_ams.requirements.models import Evidence, EvidenceStatus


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
