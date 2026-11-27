# SPDX-License-Identifier: AGPL-3.0-or-later
"""Code lists, custom fields and sensitive-field switches (D-0026, D-0033, D-0101)."""

from typing import ClassVar

from django.contrib.contenttypes.models import ContentType
from django.contrib.postgres.fields import ArrayField
from django.contrib.postgres.indexes import GinIndex
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models
from django.utils.translation import gettext_lazy as _

from open_ams.history import track
from open_ams.permissions import DEFAULT_SEE, Actor

code_validator = RegexValidator(
    r"^[a-z][a-z0-9_]*$", _("Use lower-case letters, digits and underscores, starting with a letter.")
)


class CodeList(models.Model):
    """A list staff may change (D-0033): relationship roles, contact types, group types...

    The ``code`` is what imports, layers and the API use; it does not change. It is unique; a list shared by several
    uses may replace it with one unique per use. Staff change the ``label`` and the ``order`` and retire an entry by
    turning ``active`` off (rows in use are never deleted). Layers add entries by data migration.
    """

    code = models.CharField(_("code"), max_length=50, unique=True, validators=[code_validator])
    label = models.CharField(_("label"), max_length=200)
    order = models.PositiveIntegerField(_("order"), default=0)
    active = models.BooleanField(_("active"), default=True)

    class Meta:
        abstract = True
        ordering = ("order", "label")

    def __str__(self) -> str:
        return self.label


class HasCustomFields(models.Model):
    """A record staff may extend with custom fields (D-0026): values in ``custom``, keys described by
    ``CustomFieldDefinition`` rows for this model. ``full_clean()`` validates them."""

    custom = models.JSONField(_("custom fields"), default=dict, blank=True)

    class Meta:
        abstract = True
        indexes = (GinIndex(fields=["custom"], name="%(app_label)s_%(class)s_custom"),)

    def clean(self) -> None:
        super().clean()
        from open_ams.core.custom import validate_custom

        self.custom = validate_custom(type(self), self.custom)


@track()
class CustomFieldDefinition(models.Model):
    """One custom field on one kind of record (D-0026)."""

    class Type(models.TextChoices):
        TEXT = "text", _("Text")
        NUMBER = "number", _("Number")
        DATE = "date", _("Date")
        CHOICE = "choice", _("Choice")
        BOOLEAN = "boolean", _("Yes or no")

    ACTOR_CHOICES: ClassVar = [(actor.value, actor.value) for actor in Actor]

    record_kind = models.ForeignKey(
        ContentType, on_delete=models.PROTECT, related_name="+", verbose_name=_("record kind")
    )
    key = models.CharField(_("key"), max_length=50, validators=[code_validator])
    label = models.CharField(_("label"), max_length=200)
    type = models.CharField(_("type"), max_length=10, choices=Type.choices, default=Type.TEXT)
    choices = ArrayField(
        models.CharField(max_length=200),
        default=list,
        blank=True,
        verbose_name=_("choices"),
        help_text=_("The values allowed, for a choice field."),
    )
    required = models.BooleanField(_("required"), default=False)
    help_text = models.TextField(_("help text"), blank=True)
    see = ArrayField(
        models.CharField(max_length=20, choices=ACTOR_CHOICES),
        default=list,
        blank=True,
        verbose_name=_("seen by"),
        help_text=_("Who sees the field. Empty: staff and the sync."),
    )
    edit = ArrayField(
        models.CharField(max_length=20, choices=ACTOR_CHOICES),
        default=list,
        blank=True,
        verbose_name=_("edited by"),
        help_text=_("Who edits the field; each must also see it. Empty: those of staff and the sync that see it."),
    )
    order = models.PositiveIntegerField(_("order"), default=0)
    active = models.BooleanField(
        _("active"), default=True, help_text=_("An inactive field keeps its values but is no longer checked or shown.")
    )

    class Meta:
        verbose_name = _("custom field")
        verbose_name_plural = _("custom fields")
        ordering = ("record_kind", "order", "key")
        constraints = (models.UniqueConstraint(fields=["record_kind", "key"], name="core_customfield_unique_key"),)

    def __str__(self) -> str:
        return self.label

    def clean(self) -> None:
        super().clean()
        if self.type == self.Type.CHOICE and not self.choices:
            raise ValidationError({"choices": _("A choice field needs at least one choice.")})
        if self.type != self.Type.CHOICE and self.choices:
            raise ValidationError({"choices": _("Only a choice field has choices.")})
        if not set(self.edit) <= (set(self.see) or {a.value for a in DEFAULT_SEE}):
            raise ValidationError({"edit": _("Everyone who edits the field must also see it.")})


@track()
class SensitiveField(models.Model):
    """The association has turned one sensitive catalogue field on (D-0101). Without a row the field is hidden from
    everyone; with one, those with the sensitive-data permission see it."""

    source = models.CharField(_("catalogue source"), max_length=100)
    field = models.CharField(_("field"), max_length=100)
    turned_on_at = models.DateTimeField(_("turned on"), auto_now_add=True)

    class Meta:
        verbose_name = _("sensitive field turned on")
        verbose_name_plural = _("sensitive fields turned on")
        constraints = (models.UniqueConstraint(fields=["source", "field"], name="core_sensitivefield_unique"),)

    def __str__(self) -> str:
        return f"{self.source}.{self.field}"
