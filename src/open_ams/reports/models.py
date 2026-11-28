# SPDX-License-Identifier: AGPL-3.0-or-later
"""Reports, favourites and the record of every run (D-0072, D-0171).

A ``Report`` holds a definition (versioned JSON, ``definition.py``), never SQL. Its edits are kept in history
(``@track``), so a changed shared report can be compared with what it was. ``ReportRun`` records each run: who, when,
the parameters, how it ran (at once or as a background job), the output and the row count; a background run keeps its
result in a file for ``OPEN_AMS_REPORT_KEEP_DAYS`` days. Folders are the saved lists' folders: one set of names.
"""

import secrets
import uuid

from django.conf import settings
from django.contrib.auth.models import Group
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from open_ams.history import track
from open_ams.lists.models import Folder, SavedList, Sharing


def result_file_path(instance: ReportRun, filename: str) -> str:
    return f"reports/runs/{uuid.uuid4().hex}.json.gz"


def published_file_path(instance: PublishedRun, filename: str) -> str:
    return f"reports/published/{instance.uuid.hex}.json.gz"


def new_secret() -> str:
    return secrets.token_urlsafe(32)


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
    standard_key = models.CharField(
        _("standard report"), max_length=80, unique=True, null=True, blank=True, editable=False,
        help_text=_("Set on a report shipped with the code (D-0174): nobody changes or deletes it; copy it instead."),
    )  # fmt: skip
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
        permissions = (
            ("export_report", _("Can export reports to CSV, Excel, PDF and JSON")),
            ("publish_report", _("Can publish reports and saved lists")),
        )

    def __str__(self) -> str:
        return self.name

    @property
    def is_standard(self) -> bool:
        return bool(self.standard_key)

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
    JSON = "json", _("JSON")
    NDJSON = "ndjson", _("NDJSON")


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


# --- published reports (D-0081, D-0173) ---


def _default_keep_runs() -> int:
    return settings.REPORT_PUBLISHED_KEEP_RUNS


def _default_keep_days() -> int:
    return settings.REPORT_PUBLISHED_KEEP_DAYS


@track(exclude=["secret"])
class Publication(models.Model):
    """A report or saved list published under a stable key: its runs are fetched at ``/api/v1/reports/<key>/``.

    It runs with its publisher's permissions. When the publisher can no longer run it (they left, lost a permission or
    can no longer see a column), it stops (``stopped_at``) until someone takes it over. ``secret`` is the token of its
    secret URL (empty: none); only a publication whose fields are all non-personal may have one.
    """

    key = models.SlugField(
        _("key"), max_length=80, unique=True, help_text=_("Part of the URL; changing it breaks the callers' links.")
    )
    report = models.ForeignKey(
        Report, on_delete=models.CASCADE, null=True, blank=True, related_name="publications", verbose_name=_("report")
    )
    saved_list = models.ForeignKey(
        SavedList, on_delete=models.CASCADE, null=True, blank=True, related_name="publications",
        verbose_name=_("saved list"),
    )  # fmt: skip
    publisher = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+", verbose_name=_("publisher")
    )
    max_age_minutes = models.PositiveIntegerField(
        _("maximum age (minutes)"), default=60,
        help_text=_("A fetch of a result older than this runs the report again."),
    )  # fmt: skip
    keep_runs = models.PositiveIntegerField(_("runs kept"), default=_default_keep_runs)
    keep_days = models.PositiveIntegerField(_("days runs are kept"), default=_default_keep_days)
    secret = models.CharField(_("secret URL token"), max_length=64, blank=True, editable=False)
    stopped_at = models.DateTimeField(_("stopped"), null=True, blank=True, editable=False)
    stop_reason = models.CharField(_("why it stopped"), max_length=300, blank=True, editable=False)
    created_at = models.DateTimeField(_("created"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated"), auto_now=True)

    class Meta:
        verbose_name = _("published report")
        verbose_name_plural = _("published reports")
        ordering = ("key",)
        constraints = (
            models.CheckConstraint(
                condition=models.Q(report__isnull=False, saved_list__isnull=True)
                | models.Q(report__isnull=True, saved_list__isnull=False),
                name="reports_publication_one_thing",
            ),
        )

    def __str__(self) -> str:
        return self.key

    @property
    def name(self) -> str:
        item = self.report or self.saved_list
        return item.name if item else self.key

    @property
    def source(self) -> str:
        if self.report is not None:
            return str(self.report.definition.get("source", ""))
        return self.saved_list.source if self.saved_list else ""


class PublishedRun(models.Model):
    """One stored, unchanging run of a publication for one set of parameters (``parameters_key`` is their hash)."""

    uuid = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    publication = models.ForeignKey(Publication, on_delete=models.CASCADE, related_name="runs")
    parameters = models.JSONField(_("parameters"), default=dict, blank=True)
    parameters_key = models.CharField(max_length=64)
    mode = models.CharField(_("how"), max_length=20, choices=RunMode.choices, default=RunMode.INLINE)
    state = models.CharField(_("state"), max_length=20, choices=RunState.choices, default=RunState.QUEUED)
    rows = models.PositiveIntegerField(_("rows"), null=True, blank=True)
    error = models.CharField(_("error"), max_length=300, blank=True)
    result = models.FileField(_("result"), upload_to=published_file_path, blank=True, max_length=200)
    started_at = models.DateTimeField(_("started"), default=timezone.now)
    finished_at = models.DateTimeField(_("finished"), null=True, blank=True)

    class Meta:
        verbose_name = _("published run")
        verbose_name_plural = _("published runs")
        ordering = ("-started_at", "-pk")
        indexes = (models.Index(fields=("publication", "parameters_key", "state"), name="reports_pubrun_latest"),)
        constraints = (
            models.UniqueConstraint(
                fields=("publication", "parameters_key"),
                condition=models.Q(state__in=("queued", "running")),
                name="reports_pubrun_one_active",
            ),
        )

    def __str__(self) -> str:
        return str(self.uuid)


class WebhookTarget(models.Model):
    """Where a publication's finished runs are pushed: a signed POST (D-0062, D-0081). ``secret`` signs them."""

    publication = models.ForeignKey(Publication, on_delete=models.CASCADE, related_name="webhooks")
    url = models.URLField(_("URL"), max_length=500)
    send_body = models.BooleanField(
        _("send the JSON"), default=False,
        help_text=_("Send the run's JSON in the POST when it is small enough; otherwise only links."),
    )  # fmt: skip
    secret = models.CharField(_("signing secret"), max_length=64, default=new_secret, editable=False)
    active = models.BooleanField(_("active"), default=True)
    created_at = models.DateTimeField(_("created"), auto_now_add=True)

    class Meta:
        verbose_name = _("webhook target")
        verbose_name_plural = _("webhook targets")
        ordering = ("pk",)

    def __str__(self) -> str:
        return self.url


class DeliveryState(models.TextChoices):
    PENDING = "pending", _("Waiting")
    DELIVERED = "delivered", _("Delivered")
    FAILED = "failed", _("Failed")


class WebhookDelivery(models.Model):
    """One run pushed to one target: once each (the run's ID is the idempotency key), retried with backoff."""

    uuid = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    target = models.ForeignKey(WebhookTarget, on_delete=models.CASCADE, related_name="deliveries")
    run = models.ForeignKey(PublishedRun, on_delete=models.CASCADE, related_name="deliveries")
    state = models.CharField(_("state"), max_length=20, choices=DeliveryState.choices, default=DeliveryState.PENDING)
    attempts = models.PositiveSmallIntegerField(_("attempts"), default=0)
    next_attempt_at = models.DateTimeField(_("next attempt"), default=timezone.now)
    last_status = models.PositiveSmallIntegerField(_("last answer"), null=True, blank=True)
    last_error = models.CharField(_("last error"), max_length=200, blank=True)
    created_at = models.DateTimeField(_("created"), auto_now_add=True)
    delivered_at = models.DateTimeField(_("delivered"), null=True, blank=True)

    class Meta:
        verbose_name = _("webhook delivery")
        verbose_name_plural = _("webhook deliveries")
        ordering = ("-created_at", "-pk")
        constraints = (models.UniqueConstraint(fields=("target", "run"), name="reports_delivery_once"),)
        indexes = (models.Index(fields=("state", "next_attempt_at"), name="reports_delivery_due"),)

    def __str__(self) -> str:
        return str(self.uuid)


# --- the staff dashboard (D-0074, D-0175) ---


class DashboardLayout(models.Model):
    """One staff user's dashboard: the tiles in the order they chose and the ones they hid.

    Entries are tile keys (registered tiles) or ``report:<pk>`` (a report the user added). A registered tile missing
    from ``order`` is shown after the others, so a new tile appears for everyone until they hide it.
    """

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    order = models.JSONField(_("order"), default=list, blank=True)
    hidden = models.JSONField(_("hidden"), default=list, blank=True)
    updated_at = models.DateTimeField(_("updated"), auto_now=True)

    class Meta:
        verbose_name = _("dashboard layout")
        verbose_name_plural = _("dashboard layouts")

    def __str__(self) -> str:
        return str(self.user_id)


# --- reporting views for outside tools (D-0073, D-0176) ---


class ReportingSchema(models.Model):
    """One schema of reporting views (``outside.py``): built for one staff role, granted to one database role.

    ``role`` is the staff role whose fields and rows the views hold; when it is deleted the views go with it and the
    schema stays empty until another role is set. ``views``, ``refreshed_at`` and ``error`` describe the last build.
    """

    name = models.CharField(_("schema"), max_length=63, unique=True)
    role = models.ForeignKey(
        Group, on_delete=models.SET_NULL, null=True, related_name="+", verbose_name=_("staff role")
    )
    db_role = models.CharField(_("database role"), max_length=63)
    created_at = models.DateTimeField(_("created"), auto_now_add=True)
    refreshed_at = models.DateTimeField(_("last built"), null=True, blank=True)
    views = models.PositiveIntegerField(_("views"), default=0)
    error = models.TextField(_("last error"), blank=True)

    class Meta:
        verbose_name = _("reporting schema")
        verbose_name_plural = _("reporting schemas")
        ordering = ("name",)

    def __str__(self) -> str:
        return self.name
