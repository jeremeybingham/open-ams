# SPDX-License-Identifier: AGPL-3.0-or-later
"""The messages about evidence a member submitted (D-0040, D-0062, D-0166): received, approved and not approved.
Their only merge field is the title the member gave."""

from django.utils.translation import gettext_lazy as _

from open_ams.notifications import MessageKind, register_kind

register_kind(
    MessageKind(
        "requirements.evidence_received", _("Evidence received"), topic="requirements", merge_fields=("title",)
    ),
    MessageKind(
        "requirements.evidence_approved", _("Evidence approved"), topic="requirements", merge_fields=("title",)
    ),
    MessageKind(
        "requirements.evidence_rejected", _("Evidence not approved"), topic="requirements", merge_fields=("title",)
    ),
)
