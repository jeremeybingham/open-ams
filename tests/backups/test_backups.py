# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the app knows about backups (D-0097, D-0146): the run records the backup service writes, the missed-backup
check, its gauges and pruning."""

import datetime
import logging
import re
from pathlib import Path

import pytest
from django.db.migrations.recorder import MigrationRecorder
from django.utils import timezone

from open_ams.backups import health, metrics, retention, tasks
from open_ams.backups.models import BackupRun

pytestmark = pytest.mark.django_db

SCRIPT = Path(__file__).resolve().parents[2] / "deploy" / "compose" / "backup" / "open-ams-backup"
NOW = timezone.now()


def run(kind=BackupRun.Kind.BACKUP, status=BackupRun.Status.SUCCEEDED, ago=datetime.timedelta(0), message=""):
    finished = NOW - ago
    return BackupRun.objects.create(
        kind=kind, status=status, started_at=finished, finished_at=finished, name="open-ams-x.tar.age", message=message
    )


def installed(ago: datetime.timedelta) -> None:
    MigrationRecorder.Migration.objects.update(applied=NOW - ago)


def test_the_script_writes_the_columns_the_model_has():
    insert = re.search(r"INSERT INTO backups_backuprun \(([^)]*)\)", SCRIPT.read_text())
    written = {column.strip() for column in insert.group(1).split(",")}
    columns = {field.column for field in BackupRun._meta.concrete_fields if not field.primary_key}
    assert written == columns


def test_the_scripts_insert_runs_against_the_table():
    """The same statement the script sends, with psql's :'name' variables as parameters."""
    sql = re.search(r"<< 'SQL' \|\|\n(.*?)\nSQL\n", SCRIPT.read_text(), re.S).group(1)
    names = re.findall(r":'(\w+)'", sql)
    values = {"kind": "backup", "status": "succeeded", "started": NOW.isoformat(), "name": "n", "size": "12"}
    values |= {"tables": "", "message": ""}
    from django.db import connection

    with connection.cursor() as cursor:
        cursor.execute(re.sub(r":'\w+'", "%s", sql), [values[n] for n in names])
    row = BackupRun.objects.get()
    assert (row.size_bytes, row.tables, row.status) == (12, None, "succeeded")


def test_a_backup_is_missed_after_26_hours_without_a_success():
    installed(datetime.timedelta(days=100))
    run(ago=datetime.timedelta(hours=25))
    assert not health.backup_missed(NOW)
    assert health.backup_missed(NOW + datetime.timedelta(hours=2))
    run(status=BackupRun.Status.FAILED)  # a failed run does not count
    assert health.backup_missed(NOW + datetime.timedelta(hours=2))


def test_a_new_install_has_not_missed_a_backup_yet():
    installed(datetime.timedelta(hours=3))
    assert not health.backup_missed(NOW)
    installed(datetime.timedelta(days=2))
    assert health.backup_missed(NOW)


def test_a_test_restore_is_due_each_quarter():
    installed(datetime.timedelta(days=400))
    assert health.test_restore_due(NOW)
    run(kind=BackupRun.Kind.RESTORE_TEST, ago=datetime.timedelta(days=30))
    assert not health.test_restore_due(NOW)
    run(kind=BackupRun.Kind.BACKUP)  # backups do not count as test restores
    assert health.test_restore_due(NOW + datetime.timedelta(days=70))


def test_the_morning_check_logs_a_missed_backup_and_a_due_test_restore(settings, caplog):
    settings.BACKUP_CHECK = True
    installed(datetime.timedelta(days=200))
    run(status=BackupRun.Status.FAILED, ago=datetime.timedelta(hours=2), message="failed at step: upload")
    with caplog.at_level(logging.WARNING, logger="open_ams.backups.tasks"):
        tasks.check()
    errors = [r.getMessage() for r in caplog.records if r.levelno == logging.ERROR]
    assert len(errors) == 1 and "no backup succeeded in the last 26 hours" in errors[0]
    assert "failed at step: upload" in errors[0]
    assert "no test restore in the last 92 days" in caplog.text


def test_the_morning_check_is_quiet_when_all_is_well_or_when_off(settings, caplog):
    installed(datetime.timedelta(days=200))
    settings.BACKUP_CHECK = False
    with caplog.at_level(logging.INFO, logger="open_ams.backups.tasks"):
        tasks.check()  # off: nothing, though nothing was ever backed up
    settings.BACKUP_CHECK = True
    run(ago=datetime.timedelta(hours=5))
    run(kind=BackupRun.Kind.RESTORE_TEST, ago=datetime.timedelta(days=10))
    with caplog.at_level(logging.INFO, logger="open_ams.backups.tasks"):
        tasks.check()
    assert caplog.records == []


def test_a_failed_test_restore_is_an_error(settings, caplog):
    settings.BACKUP_CHECK = True
    installed(datetime.timedelta(days=200))
    run(ago=datetime.timedelta(hours=5))
    run(kind=BackupRun.Kind.RESTORE_TEST, status=BackupRun.Status.FAILED, message="row or file counts differ")
    run(kind=BackupRun.Kind.RESTORE_TEST, ago=datetime.timedelta(days=1))
    with caplog.at_level(logging.WARNING, logger="open_ams.backups.tasks"):
        tasks.check()
    assert "the last test restore failed: row or file counts differ" in caplog.text


def test_the_gauges(settings):
    installed(datetime.timedelta(days=200))
    settings.BACKUP_CHECK = False
    assert dict(metrics._last_success()) == {("backup",): 0, ("restore_test",): 0}
    assert list(metrics._missed()) == []
    settings.BACKUP_CHECK = True
    assert list(metrics._missed()) == [((), 1)]
    last = run(ago=datetime.timedelta(hours=1))
    assert dict(metrics._last_success())[("backup",)] == last.finished_at.timestamp()
    assert list(metrics._missed()) == [((), 0)]


def test_runs_are_pruned_after_a_year():
    run(ago=datetime.timedelta(days=366))
    kept = run(ago=datetime.timedelta(days=300))
    assert retention.prune_backup_runs() == 1
    assert list(BackupRun.objects.all()) == [kept]
