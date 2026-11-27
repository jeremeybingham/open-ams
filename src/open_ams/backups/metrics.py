# SPDX-License-Identifier: AGPL-3.0-or-later
"""Backup gauges for ``/metrics`` (D-0097, D-0144): when the last backup and test restore succeeded, and whether a
backup was missed. Alert on ``open_ams_backup_missed == 1``, or on the age of the last success."""

from django.conf import settings

from open_ams.backups import health
from open_ams.backups.models import BackupRun
from open_ams.observability import register_gauge

KINDS = (BackupRun.Kind.BACKUP, BackupRun.Kind.RESTORE_TEST)


def _last_success():
    for kind in KINDS:
        last = health.last_success(kind)
        yield (str(kind),), last.finished_at.timestamp() if last else 0


def _missed():
    if settings.BACKUP_CHECK:
        yield (), 1 if health.backup_missed() else 0


register_gauge(
    "open_ams_backup_last_success_timestamp_seconds",
    "When the last backup or test restore succeeded (Unix time; 0: never)",
    ["kind"],
    _last_success,
)
register_gauge(
    "open_ams_backup_missed",
    "1 when no backup succeeded for a day (only with OPEN_AMS_BACKUP_CHECK on)",
    [],
    _missed,
)
