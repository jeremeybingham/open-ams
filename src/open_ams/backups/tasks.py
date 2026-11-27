# SPDX-License-Identifier: AGPL-3.0-or-later
"""The morning backup check (D-0097): a missed backup is an error in the logs (and in Sentry, when it is on)."""

import logging

from django.conf import settings

from open_ams.backups import health
from open_ams.backups.models import BackupRun
from open_ams.jobs import schedule

logger = logging.getLogger(__name__)


@schedule("0 8 * * *", name="open_ams.backups.check")
def check_backups() -> None:
    """At 08:00 in the association's time zone."""
    check()


def check() -> None:
    """Log a missed backup, a due test restore or a failed one, when OPEN_AMS_BACKUP_CHECK is on."""
    if not settings.BACKUP_CHECK:
        return
    if health.backup_missed():
        last = health.last_run()
        logger.error(
            "no backup succeeded in the last %d hours; last run: %s",
            health.MISSED_AFTER.total_seconds() // 3600,
            f"{last.status} {last.finished_at:%Y-%m-%dT%H:%MZ} {last.message}".strip() if last else "none",
        )
    if health.test_restore_due():
        logger.warning(
            "no test restore in the last %d days: run one (deploy/compose/README.md, Backups)",
            health.TEST_RESTORE_DUE_AFTER.days,
        )
    else:
        last = health.last_run(BackupRun.Kind.RESTORE_TEST)
        if last and last.status == BackupRun.Status.FAILED:
            logger.error("the last test restore failed: %s", last.message)
