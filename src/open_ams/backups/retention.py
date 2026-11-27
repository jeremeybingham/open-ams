# SPDX-License-Identifier: AGPL-3.0-or-later
"""Prune backup run records after a year (D-0146), like the other operational logs (D-0108)."""

import datetime

from django.utils import timezone

from open_ams.backups.models import BackupRun
from open_ams.jobs import register_pruner

KEEP = datetime.timedelta(days=365)


@register_pruner("backup runs")
def prune_backup_runs() -> int:
    return BackupRun.objects.filter(finished_at__lt=timezone.now() - KEEP).delete()[0]
