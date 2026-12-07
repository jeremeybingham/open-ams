# SPDX-License-Identifier: AGPL-3.0-or-later
"""Membership types, memberships and their terms (D-0034, D-0035, D-0037).

A membership type is data: how long a term runs and when it renews, the grace period, who may hold it, the checks a
holder must pass and the benefits it gives. A membership is held by a person or an organization, with this install's
association or with another one; anyone may hold any number, and the core ranks none of them (D-0035). Each term is
a child row with its dates and how it was granted, so billing can link an invoice to the term it pays for.

A membership gets its starting status when it is made; every later move goes through the lifecycle service
(``open_ams.memberships.lifecycle``, D-0036), which writes a ``StatusChange`` row for it. Suspensions and terminations
come from a ``MembershipBatch`` staff confirm, or from one staff member's own move (D-0041).

An online application (D-0038) makes a membership in ``applied`` with an ``Application`` beside it: the answers to the
type's questions, the results of the application checks and the checklist steps staff tick (``applications.py``).
"""

import datetime
import uuid
import zoneinfo

from django.conf import settings
from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import ArrayField, DateRangeField, RangeOperators
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import ExpressionWrapper, F, Func, OuterRef, Q, Subquery, Value
from django.utils.translation import gettext_lazy as _
from modelcluster.fields import ParentalKey
from modelcluster.models import ClusterableModel
from wagtail.models import Orderable

from open_ams.core.models import CodeList, HasCustomFields, code_validator
from open_ams.history import track
from open_ams.memberships import registry
from open_ams.people.models import Organization, Person


def association_today() -> datetime.date:
    """Today's date where the association is (``ASSOCIATION_TIME_ZONE``, D-0021)."""
    return datetime.datetime.now(zoneinfo.ZoneInfo(settings.ASSOCIATION_TIME_ZONE)).date()


class HolderKind(models.TextChoices):
    PERSON = "person", _("Person")
    ORGANIZATION = "organization", _("Organization")
    EITHER = "either", _("Person or organization")


class TermRule(models.TextChoices):
    CALENDAR = "calendar", _("Calendar: every membership renews on the same date")
    ANNIVERSARY = "anniversary", _("Anniversary: each membership renews on its join date")


class Status(models.TextChoices):
    """The lifecycle states (D-0036): fixed in code. Staff rename their labels (``StatusLabel``); the moves between
    them are the lifecycle service's (``lifecycle.ALLOWED``)."""

    APPLIED = "applied", _("Applied")
    REJECTED = "rejected", _("Rejected")
    WITHDRAWN = "withdrawn", _("Withdrawn")
    PROVISIONAL = "provisional", _("Provisional")
    ACTIVE = "active", _("Active")
    SUSPENDED = "suspended", _("Suspended")
    LAPSED = "lapsed", _("Lapsed")
    TERMINATED = "terminated", _("Terminated")
    RESIGNED = "resigned", _("Resigned")
    DECEASED = "deceased", _("Deceased")


# States in which the holder is a member for the "holds another membership type" check and the renewal-due mark.
HOLDING = (Status.ACTIVE, Status.PROVISIONAL)


@track()
class MembershipType(ClusterableModel):
    """One kind of membership the association offers, or records for another body (D-0034)."""

    code = models.CharField(_("code"), max_length=50, unique=True, validators=[code_validator])
    label = models.CharField(_("label"), max_length=200)
    description = models.TextField(_("description"), blank=True)
    active = models.BooleanField(
        _("active"), default=True, help_text=_("An inactive type keeps its memberships but takes no new ones.")
    )
    order = models.PositiveIntegerField(_("order"), default=0)
    holder_kind = models.CharField(_("held by"), max_length=20, choices=HolderKind.choices, default=HolderKind.PERSON)
    term_rule = models.CharField(_("term rule"), max_length=20, choices=TermRule.choices, default=TermRule.CALENDAR)
    term_months = models.PositiveSmallIntegerField(
        _("term length in months"), default=12, validators=[MinValueValidator(1), MaxValueValidator(120)]
    )
    renewal_month = models.PositiveSmallIntegerField(
        _("renewal month"),
        default=1,
        validators=[MinValueValidator(1), MaxValueValidator(12)],
        help_text=_("Calendar terms: the month every term starts in (1 is January)."),
    )
    renewal_day = models.PositiveSmallIntegerField(
        _("renewal day"),
        default=1,
        validators=[MinValueValidator(1), MaxValueValidator(28)],
        help_text=_("Calendar terms: the day of the month every term starts on (1 to 28)."),
    )
    grace_days = models.PositiveSmallIntegerField(
        _("grace period in days"),
        default=30,
        help_text=_("Days after a term ends during which the membership stays active and is marked renewal due."),
    )
    applications_open = models.BooleanField(
        _("takes online applications"),
        default=False,
        db_default=False,  # old code running during the upgrade inserts without it (D-0098)
        help_text=_("Members may apply for this type in the portal."),
    )
    benefits = ArrayField(
        models.CharField(max_length=50, choices=registry.benefit_choices),
        default=list,
        blank=True,
        verbose_name=_("benefits"),
    )
    created_at = models.DateTimeField(_("created"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated"), auto_now=True)

    class Meta:
        verbose_name = _("membership type")
        verbose_name_plural = _("membership types")
        ordering = ("order", "label")
        constraints = (
            models.CheckConstraint(condition=Q(term_months__gte=1, term_months__lte=120), name="memberships_type_term"),
            models.CheckConstraint(
                condition=Q(renewal_month__gte=1, renewal_month__lte=12, renewal_day__gte=1, renewal_day__lte=28),
                name="memberships_type_renewal_date",
            ),
        )

    def __str__(self) -> str:
        return self.label

    def holds(self, holder: Person | Organization) -> bool:
        """Whether this type may be held by ``holder``."""
        kind = HolderKind.PERSON if isinstance(holder, Person) else HolderKind.ORGANIZATION
        return self.holder_kind in (kind, HolderKind.EITHER)


# The history copy of the parent link is a plain foreign key: a ParentalKey's own related name rules forbid pghistory's.
@track(
    event_fields={
        "membership_type": models.ForeignKey(
            MembershipType,
            on_delete=models.DO_NOTHING,
            db_constraint=False,
            related_name="+",
            related_query_name="+",
            verbose_name=_("membership type"),
        )
    }
)
class EligibilityRule(Orderable):
    """One eligibility check on a type (D-0034): which registered check, and its settings."""

    membership_type = ParentalKey(
        MembershipType, on_delete=models.CASCADE, related_name="eligibility_checks", verbose_name=_("membership type")
    )
    check_key = models.CharField(_("check"), max_length=50, choices=registry.check_choices)
    number = models.IntegerField(
        _("number"), null=True, blank=True, help_text=_("For a check that needs a number, such as a minimum age.")
    )
    other_type = models.ForeignKey(
        MembershipType,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
        verbose_name=_("other membership type"),
        help_text=_("For a check on another membership the holder must have."),
    )
    code = models.CharField(
        _("code"), max_length=50, blank=True, help_text=_("For a check that needs a code, such as a credential type.")
    )

    class Meta(Orderable.Meta):
        verbose_name = _("eligibility check")
        verbose_name_plural = _("eligibility checks")
        ordering = ("sort_order", "pk")

    def __str__(self) -> str:
        check = registry.checks().get(self.check_key)
        return str(check.label) if check else self.check_key

    def clean(self) -> None:
        super().clean()
        check = registry.checks().get(self.check_key)
        if check is None:
            raise ValidationError({"check": _("This check is not available.")})
        needed = {"number": _("This check needs a number."), "code": _("This check needs a code.")}
        needed["other_type"] = _("This check needs the other membership type.")
        errors = {name: message for name, message in needed.items() if name in check.uses and _empty(self, name)}
        if errors:
            raise ValidationError(errors)


def _empty(rule: EligibilityRule, name: str) -> bool:
    value = rule.other_type_id if name == "other_type" else getattr(rule, name)
    return value is None or value == ""


class MembershipQuerySet(models.QuerySet):
    def with_term_end(self) -> MembershipQuerySet:
        """Annotate ``term_end``: the end of the latest term (``None`` without terms)."""
        return self.annotate(term_end=latest_term_end(""))

    def renewal_due(self, on: datetime.date | None = None) -> MembershipQuerySet:
        """Memberships in their grace period on ``on``: active or provisional, the latest term over, grace not."""
        on = on or association_today()
        grace_ends = ExpressionWrapper(F("term_end") + F("type__grace_days"), output_field=models.DateField())
        return (
            self.with_term_end()
            .filter(status__in=HOLDING, term_end__lt=on)
            .alias(grace_ends=grace_ends)
            .filter(grace_ends__gte=on)
        )


def latest_term_end(prefix: str) -> Subquery:
    """The end date of a membership's latest term; ``prefix`` is the lookup path to the membership."""
    terms = MembershipTerm.objects.filter(membership=OuterRef(f"{prefix}pk")).order_by("-end_date")
    return Subquery(terms.values("end_date")[:1], output_field=models.DateField())


@track()
class Membership(HasCustomFields):
    """A person or organization holding one membership type with one association (D-0035)."""

    uuid = models.UUIDField(_("UUID"), default=uuid.uuid4, unique=True, editable=False)
    type = models.ForeignKey(
        MembershipType, on_delete=models.PROTECT, related_name="memberships", verbose_name=_("membership type")
    )
    person = models.ForeignKey(
        Person, on_delete=models.PROTECT, null=True, blank=True, related_name="memberships", verbose_name=_("person")
    )
    organization = models.ForeignKey(
        Organization,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="memberships",
        verbose_name=_("organization"),
    )
    association = models.ForeignKey(
        Organization,
        on_delete=models.PROTECT,
        related_name="association_memberships",
        limit_choices_to={"kind": Organization.Kind.ASSOCIATION},
        verbose_name=_("association"),
        help_text=_("Who the membership is with: this association unless another is chosen."),
    )
    status = models.CharField(_("status"), max_length=20, choices=Status.choices, default=Status.ACTIVE)
    joined_on = models.DateField(_("joined"))
    ended_on = models.DateField(_("ended"), null=True, blank=True)
    created_at = models.DateTimeField(_("created"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated"), auto_now=True)

    objects = MembershipQuerySet.as_manager()

    class Meta(HasCustomFields.Meta):
        verbose_name = _("membership")
        verbose_name_plural = _("memberships")
        ordering = ("-joined_on", "pk")
        constraints = (
            models.CheckConstraint(
                condition=Q(person__isnull=False, organization__isnull=True)
                | Q(person__isnull=True, organization__isnull=False),
                name="memberships_membership_one_holder",
            ),
            models.CheckConstraint(
                condition=Q(ended_on__isnull=True) | Q(ended_on__gte=F("joined_on")),
                name="memberships_membership_dates_in_order",
            ),
        )
        indexes = (*HasCustomFields.Meta.indexes, models.Index(fields=["status"], name="memberships_status"))

    def __str__(self) -> str:
        return str(self.type)

    @property
    def holder(self) -> Person | Organization | None:
        return self.person or self.organization

    def save(self, *args, **kwargs) -> None:
        if self.association_id is None:
            self.association = default_association()
        super().save(*args, **kwargs)

    def clean_fields(self, exclude=None) -> None:
        if self.association_id is None:  # before the null check on the field
            self.association = default_association()
        super().clean_fields(exclude)

    def clean(self) -> None:
        super().clean()
        if (self.person_id is None) == (self.organization_id is None):
            raise ValidationError(_("A membership is held by one person or one organization."))
        if self.type_id is not None and not self.type.holds(self.holder):
            raise ValidationError({"type": _("This membership type cannot be held by this kind of holder.")})
        if self.association_id is not None and self.association.kind != Organization.Kind.ASSOCIATION:
            raise ValidationError({"association": _("Choose an association.")})
        if self.ended_on and self.joined_on and self.ended_on < self.joined_on:
            raise ValidationError({"ended_on": _("The end date is before the join date.")})
        for validator in registry.validators():
            validator(self)

    def current_term(self, on: datetime.date | None = None) -> MembershipTerm | None:
        on = on or association_today()
        return self.terms.filter(start_date__lte=on, end_date__gte=on).first()

    def latest_term(self) -> MembershipTerm | None:
        return self.terms.order_by("-end_date").first()

    def renewal_due(self, on: datetime.date | None = None) -> bool:
        """In the grace period on ``on`` (D-0037): still a member, the latest term over, grace not yet."""
        latest = self.latest_term()
        return latest is not None and in_grace(self, latest.end_date, on or association_today())


def in_grace(membership: Membership, term_end: datetime.date, on: datetime.date) -> bool:
    """Whether a membership whose latest term ends on ``term_end`` is in its grace period on ``on``."""
    if membership.status not in HOLDING or term_end >= on:
        return False
    return on <= term_end + datetime.timedelta(days=membership.type.grace_days)


def default_association() -> Organization:
    """This install's association (D-0206), which a membership is with unless told otherwise."""
    from open_ams.people.federation import this_association

    association = this_association()
    if association is None:
        raise ValidationError(
            {
                "association": _(
                    "This install has no association yet. Finish the first-run setup (the setup link is in the "
                    "server's log, see the install guide), or choose the association here."
                )
            }
        )
    return association


class _DateRange(Func):
    function = "DATERANGE"
    output_field = DateRangeField()


@track()
class MembershipTerm(models.Model):
    """One term of a membership, from its start to its end date (D-0037)."""

    class Granted(models.TextChoices):
        JOIN = "join", _("Joined")
        RENEWAL = "renewal", _("Renewed")
        REINSTATEMENT = "reinstatement", _("Reinstated")
        IMPORT = "import", _("Imported")
        STAFF = "staff", _("Entered by staff")

    membership = models.ForeignKey(
        Membership, on_delete=models.CASCADE, related_name="terms", verbose_name=_("membership")
    )
    start_date = models.DateField(_("start date"))
    end_date = models.DateField(_("end date"))
    granted = models.CharField(_("granted by"), max_length=20, choices=Granted.choices)
    note = models.TextField(
        _("note"),
        blank=True,
        db_default="",  # old code running during the upgrade inserts without it (D-0098)
        help_text=_("Why the term was entered by hand, or why a failed eligibility check was overridden."),
    )
    created_at = models.DateTimeField(_("created"), auto_now_add=True)

    class Meta:
        verbose_name = _("membership term")
        verbose_name_plural = _("membership terms")
        ordering = ("-start_date", "pk")
        constraints = (
            models.CheckConstraint(condition=Q(end_date__gte=F("start_date")), name="memberships_term_dates_in_order"),
            ExclusionConstraint(
                name="memberships_term_no_overlap",
                expressions=(
                    ("membership", RangeOperators.EQUAL),
                    (_DateRange("start_date", "end_date", Value("[]")), RangeOperators.OVERLAPS),
                ),
            ),
        )

    def __str__(self) -> str:
        return f"{self.start_date} to {self.end_date}"

    def clean(self) -> None:
        super().clean()
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValidationError({"end_date": _("The end date is before the start date.")})
        if self.membership_id and self.start_date and self.end_date:
            overlap = MembershipTerm.objects.filter(
                membership=self.membership_id, start_date__lte=self.end_date, end_date__gte=self.start_date
            ).exclude(pk=self.pk)
            if overlap.exists():
                raise ValidationError(_("This membership already has a term on some of these days."))


# --- the lifecycle (D-0036, D-0041) ---


@track()
class StatusLabel(models.Model):
    """The label staff give one of the fixed states (D-0036). One row per state, made by migration; staff change only
    the label. ``status_labels()`` reads them, falling back to the built-in label."""

    status = models.CharField(_("status"), max_length=20, choices=Status.choices, unique=True, editable=False)
    label = models.CharField(_("label"), max_length=200)

    class Meta:
        verbose_name = _("membership status label")
        verbose_name_plural = _("membership status labels")
        ordering = ("pk",)

    def __str__(self) -> str:
        return self.label


def status_labels() -> dict[str, str]:
    """Every state's label: the staff label when there is one, else the built-in one."""
    labels = {value: str(label) for value, label in Status.choices}
    labels.update(StatusLabel.objects.values_list("status", "label"))
    return labels


@track()
class StatusReason(CodeList):
    """Why a membership changed status (D-0036): joined, non-payment, member's request, grace period ended..."""

    class Meta(CodeList.Meta):
        verbose_name = _("status change reason")
        verbose_name_plural = _("status change reasons")


class MoveSource(models.TextChoices):
    """Who or what made a status move."""

    STAFF = "staff", _("Staff")
    BATCH = "batch", _("Confirmed batch")
    JOB = "job", _("Scheduled job")
    IMPORT = "import", _("Import")
    LAYER = "layer", _("Layer")


@track()
class MembershipBatch(models.Model):
    """A prepared set of status moves, one kind of move for many memberships, that staff review and confirm before
    anything happens (D-0041). Prepared by a job (a requirement's sanction date) or by staff."""

    class State(models.TextChoices):
        PREPARED = "prepared", _("Waiting for review")
        CONFIRMED = "confirmed", _("Confirmed")
        CANCELLED = "cancelled", _("Cancelled")

    title = models.CharField(_("title"), max_length=200)
    to_status = models.CharField(_("move to"), max_length=20, choices=Status.choices)
    reason = models.ForeignKey(StatusReason, on_delete=models.PROTECT, related_name="+", verbose_name=_("reason"))
    effective_on = models.DateField(_("takes effect"))
    note = models.TextField(_("note"), blank=True)
    state = models.CharField(_("state"), max_length=20, choices=State.choices, default=State.PREPARED)
    source = models.CharField(_("prepared by"), max_length=20, choices=MoveSource.choices, default=MoveSource.STAFF)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
        verbose_name=_("created by"),
    )
    created_at = models.DateTimeField(_("created"), auto_now_add=True)
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
        verbose_name=_("confirmed or cancelled by"),
    )
    decided_at = models.DateTimeField(_("confirmed or cancelled"), null=True, blank=True)

    class Meta:
        verbose_name = _("membership batch")
        verbose_name_plural = _("membership batches")
        ordering = ("-created_at", "-pk")
        permissions = (("confirm_membershipbatch", _("Can confirm a membership batch")),)
        constraints = (
            models.CheckConstraint(
                condition=Q(state="prepared") | Q(decided_at__isnull=False), name="memberships_batch_decided"
            ),
        )

    def __str__(self) -> str:
        return self.title


@track()
class MembershipBatchItem(models.Model):
    """One membership in a batch. Staff take it out by turning ``included`` off before confirming; once confirmed
    it links the status change made for it, or says why none was."""

    batch = models.ForeignKey(MembershipBatch, on_delete=models.CASCADE, related_name="items", verbose_name=_("batch"))
    membership = models.ForeignKey(
        Membership, on_delete=models.PROTECT, related_name="batch_items", verbose_name=_("membership")
    )
    included = models.BooleanField(_("included"), default=True)
    change = models.OneToOneField(
        "StatusChange",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="batch_item",
        verbose_name=_("status change"),
    )
    skipped = models.CharField(_("not moved because"), max_length=200, blank=True)

    class Meta:
        verbose_name = _("membership batch item")
        verbose_name_plural = _("membership batch items")
        ordering = ("pk",)
        constraints = (models.UniqueConstraint(fields=("batch", "membership"), name="memberships_batch_item_once"),)

    def __str__(self) -> str:
        return f"{self.batch_id}:{self.membership_id}"


@track()
class StatusChange(models.Model):
    """One status move of a membership (D-0036): from, to, why, who, and the day it takes effect.

    A move dated ahead is ``scheduled`` until the daily job applies it; ``from_status`` is then set to the status it
    actually moved from. A scheduled move no longer allowed when its day comes is cancelled, with the reason in
    ``cancel_note``. A move back to active from an ended or suspended state is a reinstatement on its effective day.
    """

    class State(models.TextChoices):
        SCHEDULED = "scheduled", _("Scheduled")
        APPLIED = "applied", _("Applied")
        CANCELLED = "cancelled", _("Cancelled")

    membership = models.ForeignKey(
        Membership, on_delete=models.CASCADE, related_name="status_changes", verbose_name=_("membership")
    )
    from_status = models.CharField(_("from"), max_length=20, choices=Status.choices)
    to_status = models.CharField(_("to"), max_length=20, choices=Status.choices)
    reason = models.ForeignKey(StatusReason, on_delete=models.PROTECT, related_name="+", verbose_name=_("reason"))
    note = models.TextField(_("note"), blank=True)
    effective_on = models.DateField(_("takes effect"))
    state = models.CharField(_("state"), max_length=20, choices=State.choices, default=State.SCHEDULED)
    source = models.CharField(_("made by"), max_length=20, choices=MoveSource.choices)
    batch = models.ForeignKey(
        MembershipBatch,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="changes",
        verbose_name=_("batch"),
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
        verbose_name=_("made by user"),
    )
    created_at = models.DateTimeField(_("created"), auto_now_add=True)
    applied_at = models.DateTimeField(_("applied"), null=True, blank=True)
    cancelled_at = models.DateTimeField(_("cancelled"), null=True, blank=True)
    cancel_note = models.CharField(_("why cancelled"), max_length=200, blank=True)

    class Meta:
        verbose_name = _("membership status change")
        verbose_name_plural = _("membership status changes")
        ordering = ("-effective_on", "-pk")
        permissions = (("move_membership", _("Can change a membership's status")),)
        constraints = (
            models.CheckConstraint(
                condition=Q(state="applied", applied_at__isnull=False)
                | Q(state="cancelled", cancelled_at__isnull=False)
                | Q(state="scheduled", applied_at__isnull=True, cancelled_at__isnull=True),
                name="memberships_status_change_state",
            ),
        )
        indexes = (
            models.Index(fields=["effective_on"], condition=Q(state="scheduled"), name="memberships_status_change_due"),
        )

    def __str__(self) -> str:
        return f"{self.from_status} -> {self.to_status} ({self.effective_on})"

    @property
    def is_reinstatement(self) -> bool:
        return self.to_status == Status.ACTIVE and self.from_status not in (Status.APPLIED, Status.PROVISIONAL)


# --- applications (D-0038) ---


@track()
class ChecklistStep(CodeList):
    """A step an application may need before the membership is active (D-0038): orientation attended, board approval,
    documents received. Staff pick the steps of each type; staff tick them (an event may, later)."""

    class Meta(CodeList.Meta):
        verbose_name = _("application checklist step")
        verbose_name_plural = _("application checklist steps")


_TYPE_LINK = {
    "membership_type": models.ForeignKey(
        MembershipType,
        on_delete=models.DO_NOTHING,
        db_constraint=False,
        related_name="+",
        related_query_name="+",
        verbose_name=_("membership type"),
    )
}


@track(event_fields=_TYPE_LINK)
class TypeChecklistStep(Orderable):
    """One checklist step a type's applications need."""

    membership_type = ParentalKey(
        MembershipType, on_delete=models.CASCADE, related_name="checklist_steps", verbose_name=_("membership type")
    )
    step = models.ForeignKey(ChecklistStep, on_delete=models.PROTECT, related_name="+", verbose_name=_("step"))

    class Meta(Orderable.Meta):
        verbose_name = _("checklist step")
        verbose_name_plural = _("checklist steps")
        ordering = ("sort_order", "pk")
        constraints = (models.UniqueConstraint(fields=("membership_type", "step"), name="memberships_type_step_once"),)

    def __str__(self) -> str:
        return str(self.step)


@track(event_fields=_TYPE_LINK)
class ApplicationQuestion(Orderable):
    """One question a type's application form asks (D-0038). The answer is stored on the application by ``key``."""

    class Kind(models.TextChoices):
        TEXT = "text", _("Short text")
        LONG_TEXT = "long_text", _("Long text")
        YES_NO = "yes_no", _("Yes or no")
        CHOICE = "choice", _("Choice")

    membership_type = ParentalKey(
        MembershipType,
        on_delete=models.CASCADE,
        related_name="application_questions",
        verbose_name=_("membership type"),
    )
    key = models.CharField(_("key"), max_length=50, validators=[code_validator])
    label = models.CharField(_("question"), max_length=300)
    help_text = models.CharField(_("help text"), max_length=300, blank=True)
    kind = models.CharField(_("answer"), max_length=20, choices=Kind.choices, default=Kind.TEXT)
    choices = ArrayField(
        models.CharField(max_length=200),
        default=list,
        blank=True,
        verbose_name=_("choices"),
        help_text=_("The answers allowed, for a choice question, separated by commas."),
    )
    required = models.BooleanField(_("required"), default=True)

    class Meta(Orderable.Meta):
        verbose_name = _("application question")
        verbose_name_plural = _("application questions")
        ordering = ("sort_order", "pk")
        constraints = (
            models.UniqueConstraint(fields=("membership_type", "key"), name="memberships_question_key_once"),
        )

    def __str__(self) -> str:
        return self.label

    def clean(self) -> None:
        super().clean()
        if self.kind == self.Kind.CHOICE and not self.choices:
            raise ValidationError({"choices": _("A choice question needs at least one choice.")})
        if self.kind != self.Kind.CHOICE and self.choices:
            raise ValidationError({"choices": _("Only a choice question has choices.")})


@track()
class Application(models.Model):
    """An online application for a membership type (D-0038). Its membership is made in ``applied``; where it stands
    is the membership's status. ``checks`` holds the latest results of the application checks:
    ``[{"key", "label", "passed", "reason"}]``; a failed check informs staff and rejects nothing on its own."""

    membership = models.OneToOneField(
        Membership, on_delete=models.PROTECT, related_name="application", verbose_name=_("membership")
    )
    person = models.ForeignKey(Person, on_delete=models.PROTECT, related_name="applications", verbose_name=_("person"))
    type = models.ForeignKey(
        MembershipType, on_delete=models.PROTECT, related_name="applications", verbose_name=_("membership type")
    )
    submitted_at = models.DateTimeField(_("submitted"))
    answers = models.JSONField(_("answers"), default=dict, blank=True)
    checks = models.JSONField(_("check results"), default=list, blank=True)
    checked_at = models.DateTimeField(_("checked"), null=True, blank=True)
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
        verbose_name=_("approved or rejected by"),
    )
    decided_at = models.DateTimeField(_("approved or rejected"), null=True, blank=True)
    decision_note = models.TextField(_("note"), blank=True)
    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
        verbose_name=_("submitted by staff member"),
        help_text=_("Set when staff submitted the application on the person's behalf (#183)."),
    )

    class Meta:
        verbose_name = _("membership application")
        verbose_name_plural = _("membership applications")
        ordering = ("-submitted_at", "-pk")
        permissions = (("decide_application", _("Can approve or reject a membership application")),)

    def __str__(self) -> str:
        return str(self.type)

    @property
    def failed_checks(self) -> list[dict]:
        return [result for result in self.checks if not result.get("passed")]


class ApplicationDraft(models.Model):
    """An application staff started for a person (#183, D-0201): the answers staff filled in, waiting for the person to
    review and send it in the portal. One per person and type; sending the application removes it."""

    person = models.ForeignKey(Person, on_delete=models.CASCADE, related_name="application_drafts")
    type = models.ForeignKey(MembershipType, on_delete=models.CASCADE, related_name="+")
    answers = models.JSONField(default=dict, blank=True)
    custom = models.JSONField(default=dict, blank=True)
    started_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = _("application draft")
        verbose_name_plural = _("application drafts")
        constraints = (models.UniqueConstraint(fields=("person", "type"), name="memberships_application_draft_once"),)

    def __str__(self) -> str:
        return str(self.type)


@track()
class ApplicationStep(models.Model):
    """One checklist step of one application: open until staff (or, later, an event) tick it done."""

    application = models.ForeignKey(
        Application, on_delete=models.CASCADE, related_name="steps", verbose_name=_("application")
    )
    step = models.ForeignKey(ChecklistStep, on_delete=models.PROTECT, related_name="+", verbose_name=_("step"))
    order = models.PositiveIntegerField(_("order"), default=0)
    done_at = models.DateTimeField(_("done"), null=True, blank=True)
    done_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
        verbose_name=_("ticked by"),
    )

    class Meta:
        verbose_name = _("application step")
        verbose_name_plural = _("application steps")
        ordering = ("order", "pk")
        constraints = (
            models.UniqueConstraint(fields=("application", "step"), name="memberships_application_step_once"),
        )

    def __str__(self) -> str:
        return str(self.step)
