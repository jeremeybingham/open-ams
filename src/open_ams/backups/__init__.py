# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the app knows about backups (D-0097, D-0146).

The backups themselves are made by the backup service outside the app (``deploy/compose/backup/open-ams-backup``):
a nightly encrypted ``pg_dump`` and the media files, sent off the server. Each backup and restore it runs writes a
``BackupRun`` row. From those rows the app:

- shows the time of the last good backup and test restore in ``/metrics``
  (``open_ams_backup_last_success_timestamp_seconds``);
- with ``OPEN_AMS_BACKUP_CHECK`` on, logs an error each morning when no backup succeeded for a day, and a warning
  when there was no test restore for a quarter; ``open_ams_backup_missed`` is 1 while that holds. The staff work
  queue and dashboard (v0.2) will read ``health.backup_missed()`` and ``health.last_success()``.
"""
