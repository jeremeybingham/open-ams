# SPDX-License-Identifier: AGPL-3.0-or-later
"""Reports, favourites and the record of every run (D-0072, D-0171).

A ``Report`` holds a definition (versioned JSON, ``definition.py``), never SQL. Its edits are kept in history
(``@track``), so a changed shared report can be compared with what it was. ``ReportRun`` records each run: who, when,
the parameters, how it ran (at once or as a background job), the output and the row count; a background run keeps its
result in a file for ``OPEN_AMS_REPORT_KEEP_DAYS`` days. Folders are the saved lists' folders: one set of names.
"""

import uuid

from django.conf import settings
from django.contrib.auth.models import Group
from django.db import models
from django.utils.translation import gettext_lazy as _

from open_ams.history import track
from open_ams.lists.models import Folder, Sharing


def result_file_path(instance: ReportRun, filename: str) -> str:
    return f"reports/runs/{uuid.uuid4().hex}.json.gz"


@track()
class Report(models.Model):
    name = models.CharField(_("name"), max_length=200)
    description = models.TextField(_("description"), blank=True)
    folder = models.ForeignKey(
        Folder, on_delete=models.SET_NULL, null=True, blank=True, related_name="reports", verbose_name=_("folder")
    )
    definition = models.JSONField(_("definition"))
    sharing = models.CharField(_("shared with"), max_length=20, choices=Sharing.choices, default=Sharing.PRIVATE)
    roles = models.ManyToManyField(Group, blank=True, related_name="+", verbose_name=_("roles"))
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+",
        verbose_name=_("owner"),
    )  # fmt: skip
    copied_from = models.ForeignKey(
        "self", on_delete=models.SET_NULL, null=True, blank=True, related_name="+", verbose_name=_("copied from")
    )
    problem = models.CharField(
        _("problem"), max_length=500, blank=True,
        help_text=_("Why the definition no longer fits the catalogue, found by the upgrade check."),
    )  # fmt: skip
    created_at = models.DateTimeField(_("created"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated"), auto_now=True)

    class Meta:
        verbose_name = _("report")
        verbose_name_plural = _("reports")
        ordering = ("name", "pk")
        permissions = (("export_report", _("Can export reports to CSV, Excel and PDF")),)

    def __str__(self) -> str:
        return self.name

    @property
    def shape(self) -> str:
        return str(self.definition.get("shape", "")) if isinstance(self.definition, dict) else ""


class Favourite(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    report = models.ForeignKey(Report, on_delete=models.CASCADE, related_name="favourites")
    added_at = models.DateTimeField(_("added"), auto_now_add=True)

    class Meta:
        verbose_name = _("favourite report")
        verbose_name_plural = _("favourite reports")
        constraints = (models.UniqueConstraint(fields=("user", "report"), name="reports_favourite_once"),)

    def __str__(self) -> str:
        return f"{self.user_id}:{self.report_id}"


class RunState(models.TextChoices):
    QUEUED = "queued", _("Waiting")
    RUNNING = "running", _("Running")
    DONE = "done", _("Done")
    FAILED = "failed", _("Failed")


class RunMode(models.TextChoices):
    INLINE = "inline", _("At once")
    BACKGROUND = "background", _("In the background")


class Output(models.TextChoices):
    SCREEN = "screen", _("Screen")
    CSV = "csv", _("CSV")
    XLSX = "xlsx", _("Excel")
    PDF = "pdf", _("PDF")


class ReportRun(models.Model):
    """One run of a report. Parameters are the values staff chose (no names are logged with them, D-0099)."""

    report = models.ForeignKey(
        Report, on_delete=models.SET_NULL, null=True, blank=True, related_name="runs", verbose_name=_("report")
    )
    definition = models.JSONField(_("definition"))
    parameters = models.JSONField(_("parameters"), default=dict, blank=True)
    by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+", verbose_name=_("by")
    )
    mode = models.CharField(_("how"), max_length=20, choices=RunMode.choices, default=RunMode.INLINE)
    output = models.CharField(_("output"), max_length=20, choices=Output.choices, default=Output.SCREEN)
    state = models.CharField(_("state"), max_length=20, choices=RunState.choices, default=RunState.QUEUED)
    rows = models.PositiveIntegerField(_("rows"), null=True, blank=True)
    error = models.CharField(_("error"), max_length=300, blank=True)
    result = models.FileField(_("result"), upload_to=result_file_path, blank=True, max_length=200)
    started_at = models.DateTimeField(_("started"), auto_now_add=True)
    finished_at = models.DateTimeField(_("finished"), null=True, blank=True)

    class Meta:
        verbose_name = _("report run")
        verbose_name_plural = _("report runs")
        ordering = ("-started_at", "-pk")
        indexes = (models.Index(fields=("state", "started_at"), name="reports_run_state"),)

    def __str__(self) -> str:
        return f"{self.report_id}:{self.started_at:%Y-%m-%d %H:%M}"
