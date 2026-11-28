# SPDX-License-Identifier: AGPL-3.0-or-later
"""Saved lists, their folders and static rows, tags and the record of bulk actions (D-0071, D-0170).

A ``SavedList`` holds a source key, a filter definition (versioned JSON, never SQL) and its columns (field paths). A
static list also keeps the primary keys of the rows found when it was saved (``SavedListRow``); its screen shows those
rows with their values of today. ``Tag`` is a label staff put on people (``PersonTag``), from a list's bulk action;
filters reach tags through the people source's ``tags`` relation. ``BulkActionRun`` records each bulk action: who,
which list, what and how many rows (counts only, D-0099).
"""

from django.conf import settings
from django.contrib.auth.models import Group
from django.db import models
from django.utils.translation import gettext_lazy as _

from open_ams.core.models import CodeList
from open_ams.history import track
from open_ams.people.models import Person
from open_ams.reporting import filters


class Folder(models.Model):
    name = models.CharField(_("name"), max_length=100, unique=True)
    created_at = models.DateTimeField(_("created"), auto_now_add=True)

    class Meta:
        verbose_name = _("list folder")
        verbose_name_plural = _("list folders")
        ordering = ("name",)

    def __str__(self) -> str:
        return self.name


class Kind(models.TextChoices):
    DYNAMIC = "dynamic", _("Dynamic: found again each time it is opened")
    STATIC = "static", _("Static: the rows found when it was saved")


class Sharing(models.TextChoices):
    PRIVATE = "private", _("Only me")
    ROLES = "roles", _("Staff in the chosen roles")
    STAFF = "staff", _("All staff")


@track()
class SavedList(models.Model):
    name = models.CharField(_("name"), max_length=200)
    description = models.TextField(_("description"), blank=True)
    folder = models.ForeignKey(
        Folder, on_delete=models.SET_NULL, null=True, blank=True, related_name="lists", verbose_name=_("folder")
    )
    source = models.CharField(_("rows"), max_length=50)
    definition = models.JSONField(_("filter"), default=filters.empty)
    columns = models.JSONField(_("columns"), default=list)
    kind = models.CharField(_("kind"), max_length=20, choices=Kind.choices, default=Kind.DYNAMIC)
    sharing = models.CharField(_("shared with"), max_length=20, choices=Sharing.choices, default=Sharing.PRIVATE)
    roles = models.ManyToManyField(Group, blank=True, related_name="+", verbose_name=_("roles"))
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+",
        verbose_name=_("owner"),
    )  # fmt: skip
    snapshot_at = models.DateTimeField(_("rows taken"), null=True, blank=True)
    created_at = models.DateTimeField(_("created"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated"), auto_now=True)

    class Meta:
        verbose_name = _("saved list")
        verbose_name_plural = _("saved lists")
        ordering = ("name", "pk")
        permissions = (("export_savedlist", _("Can export saved lists to CSV and Excel")),)

    def __str__(self) -> str:
        return self.name

    @property
    def static(self) -> bool:
        return self.kind == Kind.STATIC


class SavedListRow(models.Model):
    """One row of a static list: the primary key of a row of the list's source."""

    saved_list = models.ForeignKey(SavedList, on_delete=models.CASCADE, related_name="rows")
    row_pk = models.BigIntegerField()

    class Meta:
        verbose_name = _("static list row")
        verbose_name_plural = _("static list rows")
        constraints = (models.UniqueConstraint(fields=("saved_list", "row_pk"), name="lists_row_once"),)

    def __str__(self) -> str:
        return f"{self.saved_list_id}:{self.row_pk}"


@track()
class Tag(CodeList):
    """A label staff put on people from a list (D-0170): "2027 gala invitation", "needs a call"."""

    class Meta(CodeList.Meta):
        verbose_name = _("tag")
        verbose_name_plural = _("tags")


@track()
class PersonTag(models.Model):
    person = models.ForeignKey(Person, on_delete=models.CASCADE, related_name="tags", verbose_name=_("person"))
    tag = models.ForeignKey(Tag, on_delete=models.PROTECT, related_name="people", verbose_name=_("tag"))
    added_at = models.DateTimeField(_("added"), auto_now_add=True)
    added_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+",
        verbose_name=_("added by"),
    )  # fmt: skip

    class Meta:
        verbose_name = _("person's tag")
        verbose_name_plural = _("people's tags")
        constraints = (models.UniqueConstraint(fields=("person", "tag"), name="lists_persontag_once"),)

    def __str__(self) -> str:
        return str(self.tag)


class BulkActionRun(models.Model):
    """One bulk action run from a list, after the staff member confirmed it."""

    saved_list = models.ForeignKey(
        SavedList, on_delete=models.SET_NULL, null=True, blank=True, related_name="action_runs",
        verbose_name=_("list"),
    )  # fmt: skip
    action = models.CharField(_("action"), max_length=50)
    rows = models.PositiveIntegerField(_("rows"))
    changed = models.PositiveIntegerField(_("changed"))
    by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+", verbose_name=_("by")
    )
    at = models.DateTimeField(_("when"), auto_now_add=True)

    class Meta:
        verbose_name = _("bulk action run")
        verbose_name_plural = _("bulk action runs")
        ordering = ("-at", "-pk")

    def __str__(self) -> str:
        return f"{self.action} {self.at:%Y-%m-%d %H:%M}"
