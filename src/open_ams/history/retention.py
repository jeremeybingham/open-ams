# SPDX-License-Identifier: AGPL-3.0-or-later
"""Prune login and access records after their retention period (D-0108). Change history is kept forever."""

import datetime

from django.conf import settings
from django.utils import timezone

from open_ams.history.models import AccessRecord, LoginRecord
from open_ams.jobs import register_pruner


def _cutoff() -> datetime.datetime:
    return timezone.now() - datetime.timedelta(days=settings.RETENTION_ACCESS_RECORDS_DAYS)


@register_pruner("login records")
def prune_login_records() -> int:
    return LoginRecord.objects.filter(at__lt=_cutoff()).delete()[0]


@register_pruner("access records")
def prune_access_records() -> int:
    return AccessRecord.objects.filter(at__lt=_cutoff()).delete()[0]
