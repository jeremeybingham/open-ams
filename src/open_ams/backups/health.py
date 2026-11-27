# SPDX-License-Identifier: AGPL-3.0-or-later
"""Is the install backed up? For the morning check, ``/metrics``, and the staff work queue and dashboard (v0.2)."""

import datetime

from django.db.migrations.recorder import MigrationRecorder
from django.utils import timezone

from open_ams.backups.models import BackupRun

# A nightly backup is missed when none has succeeded for this long (a day, and slack for a slow night).
MISSED_AFTER = datetime.timedelta(hours=26)
# D-0097 asks for a test restore every quarter.
TEST_RESTORE_DUE_AFTER = datetime.timedelta(days=92)


def last_success(kind: str = BackupRun.Kind.BACKUP) -> BackupRun | None:
    return BackupRun.objects.filter(kind=kind, status=BackupRun.Status.SUCCEEDED).order_by("-finished_at").first()


def last_run(kind: str = BackupRun.Kind.BACKUP) -> BackupRun | None:
    return BackupRun.objects.filter(kind=kind).order_by("-finished_at").first()


def installed_at() -> datetime.datetime | None:
    """When the first migration ran: an install younger than MISSED_AFTER has not missed a backup yet."""
    first = MigrationRecorder.Migration.objects.order_by("applied").first()
    return first.applied if first else None


def _overdue(kind: str, after: datetime.timedelta, now: datetime.datetime | None) -> bool:
    now = now or timezone.now()
    last = last_success(kind)
    since = last.finished_at if last else installed_at()
    return since is None or now - since > after


def backup_missed(now: datetime.datetime | None = None) -> bool:
    """No backup succeeded within MISSED_AFTER (or since the install, when it is older than that)."""
    return _overdue(BackupRun.Kind.BACKUP, MISSED_AFTER, now)


def test_restore_due(now: datetime.datetime | None = None) -> bool:
    """No test restore succeeded within TEST_RESTORE_DUE_AFTER (or since the install)."""
    return _overdue(BackupRun.Kind.RESTORE_TEST, TEST_RESTORE_DUE_AFTER, now)
