# SPDX-License-Identifier: AGPL-3.0-or-later
"""The messages of membership applications (D-0038, D-0062): received, approved and rejected. Their only merge field
is the membership type's label."""

from django.utils.translation import gettext_lazy as _

from open_ams.notifications import MessageKind, register_kind

register_kind(
    MessageKind(
        "memberships.application_received",
        _("Membership application received"),
        topic="membership",
        merge_fields=("membership_type",),
    ),
    MessageKind(
        "memberships.application_started",
        _("Membership application started for you"),
        topic="membership",
        merge_fields=("membership_type", "apply_url"),
    ),
    MessageKind(
        "memberships.application_approved",
        _("Membership application approved"),
        topic="membership",
        merge_fields=("membership_type",),
    ),
    MessageKind(
        "memberships.application_rejected",
        _("Membership application not approved"),
        topic="membership",
        merge_fields=("membership_type",),
    ),
)
