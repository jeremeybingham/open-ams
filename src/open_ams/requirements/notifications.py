# SPDX-License-Identifier: AGPL-3.0-or-later
"""The requirements module's messages (D-0062): about evidence a member submitted (D-0040, D-0166: received,
approved and not approved; the only merge field is the title the member gave), and the reminders (D-0041, D-0168)
about a requirement's deadline and a credential's expiry, before and after it. Reminders carry the rule's label or
the credential type's, never a credential number."""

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
register_kind(
    MessageKind(
        "requirements.reminder", _("Requirement reminder"), topic="requirements",
        merge_fields=("requirement", "deadline", "days", "overdue"),
    ),
    MessageKind(
        "requirements.credential_reminder", _("Credential expiry reminder"), topic="requirements",
        merge_fields=("credential", "expires_on", "days", "expired"),
    ),
)  # fmt: skip
