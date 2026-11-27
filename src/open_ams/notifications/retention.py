# SPDX-License-Identifier: AGPL-3.0-or-later
"""Prune old message bodies (D-0108: two years by default). The record (who, when, subject, status) stays."""

import datetime

from django.conf import settings
from django.utils import timezone

from open_ams.jobs import register_pruner
from open_ams.notifications.models import Message


@register_pruner("message bodies")
def prune_message_bodies() -> int:
    """Clear the merge data and bodies of messages created longer ago than the retention period."""
    cutoff = timezone.now() - datetime.timedelta(days=settings.RETENTION_MESSAGE_BODIES_DAYS)
    return Message.objects.filter(created_at__lt=cutoff, body_pruned_at__isnull=True).update(
        merge_data={}, text_body="", html_body="", body_pruned_at=timezone.now()
    )
