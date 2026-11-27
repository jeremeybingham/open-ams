# SPDX-License-Identifier: AGPL-3.0-or-later
"""Prune the rows of old imports (D-0136): they copy the file's personal data. The run and its counts stay; the
changes themselves are in the change history, which is kept forever (D-0108)."""

import datetime

from django.conf import settings
from django.db.models import Q
from django.utils import timezone

from open_ams.imports.models import ImportRow, ImportRun
from open_ams.jobs import register_pruner


@register_pruner("import rows")
def prune_import_rows() -> int:
    """Delete the rows of imports finished, or uploaded and never started, longer ago than the retention period."""
    cutoff = timezone.now() - datetime.timedelta(days=settings.RETENTION_IMPORT_ROWS_DAYS)
    runs = ImportRun.objects.filter(rows_pruned_at__isnull=True).filter(
        Q(finished_at__lt=cutoff) | Q(started_at__isnull=True, created_at__lt=cutoff)
    )
    ids = list(runs.values_list("pk", flat=True))
    deleted = ImportRow.objects.filter(run__in=ids).delete()[0]
    ImportRun.objects.filter(pk__in=ids).update(rows_pruned_at=timezone.now())
    return deleted
