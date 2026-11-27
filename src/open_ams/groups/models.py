# SPDX-License-Identifier: AGPL-3.0-or-later
"""Groups and the terms persons serve in them (D-0028, D-0134).

A group has a type and an optional parent (a subcommittee under its committee, a chapter under a region). A group
membership is one term: a person holds one position in one group from a start date to an end date. A new term is a
new row; past terms stay, so the history of who chaired what is a plain query.
"""

import datetime
import uuid
import zoneinfo

from django.conf import settings
from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import DateRangeField, RangeOperators
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Func, Q, Value
from django.db.models.functions import Lower
from django.utils.translation import gettext_lazy as _

from open_ams.core.models import CodeList, HasCustomFields
from open_ams.history import track
from open_ams.people.models import Person


def association_today() -> datetime.date:
    """Today's date where the association is (``ASSOCIATION_TIME_ZONE``, D-0021)."""
    return datetime.datetime.now(zoneinfo.ZoneInfo(settings.ASSOCIATION_TIME_ZONE)).date()


def _in_force(on: datetime.date) -> Q:
    """Rows whose start and end dates (either may be open) include ``on``."""
    return (Q(start_date__isnull=True) | Q(start_date__lte=on)) & (Q(end_date__isnull=True) | Q(end_date__gte=on))


class _DatedQuerySet(models.QuerySet):
    def current(self, on: datetime.date | None = None) -> _DatedQuerySet:
        """The rows in force on ``on`` (default: today where the association is)."""
        return self.filter(_in_force(on or association_today()))


def _dates_in_order(prefix: str) -> models.CheckConstraint:
    return models.CheckConstraint(
        condition=Q(end_date__isnull=True) | Q(start_date__isnull=True) | Q(end_date__gte=F("start_date")),
        name=f"{prefix}_dates_in_order",
    )


def _check_dates(start: datetime.date | None, end: datetime.date | None) -> None:
    if start and end and end < start:
        raise ValidationError({"end_date": _("The end date is before the start date.")})


# --- code lists (D-0033) ---


@track()
class GroupType(CodeList):
    """What kind of group: board, committee, chapter, interest group, task force..."""

    class Meta(CodeList.Meta):
        verbose_name = _("group type")
        verbose_name_plural = _("group types")


@track()
class Position(CodeList):
    """What a person is in a group: chair, vice chair, member, staff liaison..."""

    class Meta(CodeList.Meta):
        verbose_name = _("position")
        verbose_name_plural = _("positions")


# --- records ---


@track()
class Group(HasCustomFields):
    """A board, committee, chapter or other group of persons."""

    class Visibility(models.TextChoices):
        STAFF = "staff", _("Staff only")
        MEMBERS = "members", _("Members")
        PUBLIC = "public", _("Public")

    uuid = models.UUIDField(_("UUID"), default=uuid.uuid4, unique=True, editable=False)
    name = models.CharField(_("name"))
    type = models.ForeignKey(GroupType, on_delete=models.PROTECT, related_name="groups", verbose_name=_("type"))
    parent = models.ForeignKey(
        "self",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="children",
        verbose_name=_("parent group"),
    )
    description = models.TextField(_("description"), blank=True)
    start_date = models.DateField(_("start date"), null=True, blank=True)
    end_date = models.DateField(
        _("end date"), null=True, blank=True, help_text=_("When the group was dissolved. Empty while it is active.")
    )
    visibility = models.CharField(
        _("visibility"),
        max_length=10,
        choices=Visibility.choices,
        default=Visibility.STAFF,
        help_text=_("Who may see that the group exists: staff only, members too, or everyone."),
    )
    created_at = models.DateTimeField(_("created"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated"), auto_now=True)

    objects = _DatedQuerySet.as_manager()

    class Meta(HasCustomFields.Meta):
        verbose_name = _("group")
        verbose_name_plural = _("groups")
        ordering = ("name", "pk")
        constraints = (
            models.CheckConstraint(condition=~Q(name=""), name="groups_group_has_a_name"),
            models.CheckConstraint(condition=~Q(parent=F("pk")), name="groups_group_not_own_parent"),
            _dates_in_order("groups_group"),
        )
        indexes = (*HasCustomFields.Meta.indexes, models.Index(Lower("name"), name="groups_group_name"))

    def __str__(self) -> str:
        return self.name

    def clean(self) -> None:
        super().clean()
        _check_dates(self.start_date, self.end_date)
        seen = {self.pk} if self.pk else set()
        parent = self.parent
        while parent is not None:
            if parent.pk in seen or parent is self:
                raise ValidationError({"parent": _("A group cannot be its own parent, directly or not.")})
            seen.add(parent.pk)
            parent = parent.parent


class _DateRange(Func):
    function = "DATERANGE"
    output_field = DateRangeField()


@track()
class GroupMembership(models.Model):
    """One term: a person in one position in one group. The same person may hold several positions at once (member
    and secretary), but never the same position in the same group twice over the same days (a database exclusion
    constraint)."""

    group = models.ForeignKey(Group, on_delete=models.CASCADE, related_name="memberships", verbose_name=_("group"))
    person = models.ForeignKey(
        Person, on_delete=models.CASCADE, related_name="group_memberships", verbose_name=_("person")
    )
    position = models.ForeignKey(
        Position, on_delete=models.PROTECT, related_name="group_memberships", verbose_name=_("position")
    )
    start_date = models.DateField(_("start date"), null=True, blank=True)
    end_date = models.DateField(_("end date"), null=True, blank=True)
    created_at = models.DateTimeField(_("created"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated"), auto_now=True)

    objects = _DatedQuerySet.as_manager()

    class Meta:
        verbose_name = _("group membership")
        verbose_name_plural = _("group memberships")
        ordering = ("-start_date", "pk")
        constraints = (
            _dates_in_order("groups_groupmembership"),
            ExclusionConstraint(
                name="groups_groupmembership_no_overlapping_terms",
                expressions=(
                    ("group", RangeOperators.EQUAL),
                    ("person", RangeOperators.EQUAL),
                    ("position", RangeOperators.EQUAL),
                    (_DateRange("start_date", "end_date", Value("[]")), RangeOperators.OVERLAPS),
                ),
            ),
        )

    def __str__(self) -> str:
        return f"{self.position} ({self.group})"

    def clean(self) -> None:
        super().clean()
        _check_dates(self.start_date, self.end_date)
        if not (self.group_id and self.person_id and self.position_id):
            return
        start, end = self.start_date or datetime.date.min, self.end_date or datetime.date.max
        overlapping = (
            GroupMembership.objects.filter(group=self.group_id, person=self.person_id, position=self.position_id)
            .exclude(pk=self.pk)
            .filter(Q(start_date__isnull=True) | Q(start_date__lte=end))
            .filter(Q(end_date__isnull=True) | Q(end_date__gte=start))
        )
        if overlapping.exists():
            raise ValidationError(_("This person already holds this position in this group for some of these dates."))
