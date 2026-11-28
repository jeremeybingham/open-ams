# SPDX-License-Identifier: AGPL-3.0-or-later
"""Prune API calls after ``OPEN_AMS_RETENTION_API_CALLS_DAYS`` (D-0108: one year)."""

import datetime

from django.conf import settings
from django.utils import timezone

from open_ams.api.models import ApiCall
from open_ams.jobs import register_pruner


@register_pruner("api calls")
def prune_api_calls() -> int:
    cutoff = timezone.now() - datetime.timedelta(days=settings.RETENTION_API_CALLS_DAYS)
    return ApiCall.objects.filter(at__lt=cutoff).delete()[0]
