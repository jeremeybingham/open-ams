# SPDX-License-Identifier: AGPL-3.0-or-later
from django.db import models
from django.utils.translation import gettext_lazy as _


class BackupRun(models.Model):
    """One backup or restore run by the backup service. The service writes these rows with plain SQL
    (``open-ams-backup``, ``record``): a change to the columns changes that script too."""

    class Kind(models.TextChoices):
        BACKUP = "backup", _("Backup")
        RESTORE_TEST = "restore_test", _("Test restore")
        RESTORE = "restore", _("Restore")

    class Status(models.TextChoices):
        SUCCEEDED = "succeeded", _("Succeeded")
        FAILED = "failed", _("Failed")

    kind = models.CharField(_("kind"), max_length=20, choices=Kind)
    status = models.CharField(_("status"), max_length=20, choices=Status)
    started_at = models.DateTimeField(_("started"))
    finished_at = models.DateTimeField(_("finished"))
    name = models.CharField(_("backup file"), max_length=100, blank=True)
    size_bytes = models.BigIntegerField(_("size in bytes"), null=True, blank=True)
    tables = models.IntegerField(_("tables"), null=True, blank=True)
    message = models.CharField(_("message"), max_length=200, blank=True)

    class Meta:
        verbose_name = _("backup run")
        verbose_name_plural = _("backup runs")
        ordering = ("-finished_at",)
        indexes = (models.Index(fields=["kind", "status", "-finished_at"], name="backups_run_kind_status"),)

    def __str__(self) -> str:
        return f"{self.kind} {self.status} {self.finished_at:%Y-%m-%d %H:%M}"
