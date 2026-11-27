# SPDX-License-Identifier: AGPL-3.0-or-later
"""Saved mappings, import runs and their rows (D-0032, D-0136).

A run is the record of one import: who, when, which importer, the mapping and the counts. Its rows hold the file's
cells and what happened to each; they are personal data, so they are pruned after
``OPEN_AMS_RETENTION_IMPORT_ROWS_DAYS`` while the run and its counts stay.
"""

from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _

from open_ams.history import track


@track()
class ImportMapping(models.Model):
    """A mapping staff saved to use again: file column → field key, and the key rows are matched on."""

    name = models.CharField(_("name"), max_length=200)
    importer = models.CharField(_("importer"), max_length=100)
    columns = models.JSONField(_("columns"), default=dict)
    match_on = models.CharField(_("match on"), max_length=100, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name=_("created by"),
    )
    created_at = models.DateTimeField(_("created"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated"), auto_now=True)

    class Meta:
        verbose_name = _("import mapping")
        verbose_name_plural = _("import mappings")
        ordering = ("importer", "name")
        constraints = (models.UniqueConstraint(fields=["importer", "name"], name="imports_mapping_unique_name"),)

    def __str__(self) -> str:
        return self.name


class ImportRun(models.Model):
    """One uploaded file and what was done with it."""

    class Status(models.TextChoices):
        UPLOADED = "uploaded", _("Uploaded")
        TESTING = "testing", _("Test run queued")
        TESTED = "tested", _("Tested")
        RUNNING = "running", _("Import queued")
        FINISHED = "finished", _("Finished")
        FAILED = "failed", _("Failed")

    importer = models.CharField(_("importer"), max_length=100)
    filename = models.CharField(_("file name"), max_length=255)
    status = models.CharField(_("status"), max_length=10, choices=Status.choices, default=Status.UPLOADED)
    headers = models.JSONField(_("column names"), default=list)
    columns = models.JSONField(_("mapping"), default=dict, blank=True, help_text=_("File column → field key."))
    match_on = models.CharField(_("match on"), max_length=100, blank=True)
    row_count = models.PositiveIntegerField(_("rows"), default=0)
    test_counts = models.JSONField(_("test run counts"), default=dict, blank=True)
    counts = models.JSONField(_("counts"), default=dict, blank=True)
    error = models.CharField(_("error"), max_length=200, blank=True, help_text=_("Why the job failed (no data)."))
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name=_("uploaded by"),
    )
    created_at = models.DateTimeField(_("uploaded"), auto_now_add=True)
    tested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name=_("tested by"),
    )
    tested_at = models.DateTimeField(_("tested"), null=True, blank=True)
    started_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name=_("started by"),
    )
    started_at = models.DateTimeField(_("started"), null=True, blank=True)
    finished_at = models.DateTimeField(_("finished"), null=True, blank=True)
    rows_pruned_at = models.DateTimeField(_("rows deleted"), null=True, blank=True)

    class Meta:
        verbose_name = _("import")
        verbose_name_plural = _("imports")
        ordering = ("-created_at", "-pk")

    def __str__(self) -> str:
        return f"{self.importer} {self.created_at:%Y-%m-%d %H:%M}"


class ImportRow(models.Model):
    """One data row of a run: its cells by column name, and the outcome of the test run and of the import."""

    run = models.ForeignKey(ImportRun, on_delete=models.CASCADE, related_name="rows", verbose_name=_("import"))
    number = models.PositiveIntegerField(_("row"), help_text=_("1 is the first row after the column names."))
    values = models.JSONField(_("values"), default=dict)
    test_action = models.CharField(_("test run outcome"), max_length=10, blank=True)
    test_messages = models.JSONField(_("test run messages"), default=list, blank=True)
    test_duplicates = models.PositiveIntegerField(_("possible duplicates in the test run"), default=0)
    action = models.CharField(_("outcome"), max_length=10, blank=True)
    messages = models.JSONField(_("messages"), default=list, blank=True)
    record_uuid = models.UUIDField(_("record UUID"), null=True, blank=True)
    duplicates = models.PositiveIntegerField(_("possible duplicates flagged"), default=0)

    class Meta:
        verbose_name = _("import row")
        verbose_name_plural = _("import rows")
        ordering = ("run", "number")
        constraints = (models.UniqueConstraint(fields=["run", "number"], name="imports_row_unique_number"),)

    def __str__(self) -> str:
        return f"{self.run_id}:{self.number}"
