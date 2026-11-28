# SPDX-License-Identifier: AGPL-3.0-or-later
"""Credentials (D-0042, D-0165) and evidence (D-0040, D-0166).

**Credentials** are licenses, designations and certifications a person holds.

The type is a code list staff may change; each type has a fixed kind (license, designation, certification, other)
that reports group on. The stored status is what the issuer says (active, suspended...); whether a credential has
expired is worked out from its expiry date, never stored, so nothing has to run at midnight to keep it true. A
credential is **valid on a day** when it is active and the day falls between its issue and expiry dates (either
may be open).

**Evidence** is one record of learning a person did (a course, continuing-education hours): its kind (a code list),
hours, completion date, where it came from, who entered it, an optional file and a link to what created it. Only
**approved** evidence counts; staff, imports and outside systems enter it approved, a member's own submission waits
for staff to approve it.

**Requirements** (D-0039, D-0167) are rules on membership types: a rule type from ``rules.py`` with its settings and
its cycle. People excused from one get an exemption (or hold an exempt type). The engine (``engine.py``) stores a
status per person, rule and cycle: met, due, overdue or exempt.

**Consequences** (D-0041, D-0168): each rule and each credential type has a reminder schedule (days before and after
the deadline or expiry); a rule may also name the days after its deadline on which a suspension and a termination
are prepared as a membership batch for staff to confirm. ``Reminder`` and ``Sanction`` record what was sent and
prepared, so nothing is sent or prepared twice (``consequences.py``).
"""

import datetime
import pathlib
import uuid
from decimal import Decimal

from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.contrib.postgres.fields import ArrayField
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import F, Q
from django.utils.translation import gettext_lazy as _

from open_ams.core.models import CodeList, HasCustomFields, code_validator
from open_ams.groups.models import association_today
from open_ams.history import track
from open_ams.memberships.models import MembershipBatch
from open_ams.people.models import Organization, Person
from open_ams.requirements import rules


def default_reminders_before() -> list[int]:
    """The reminder schedule a new rule or credential type starts with (D-0041): 90, 60 and 30 days before."""
    return [90, 60, 30]


def default_reminders_after() -> list[int]:
    """The reminders a new rule starts with after its deadline: the day after, and 30 days after."""
    return [1, 30]


def reminder_days(verbose_name: str, help_text: str, default) -> ArrayField:
    return ArrayField(
        models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(3650)]),
        verbose_name=verbose_name,
        default=default,
        blank=True,
        help_text=help_text,
    )


class CredentialKind(models.TextChoices):
    LICENSE = "license", _("License")
    DESIGNATION = "designation", _("Designation")
    CERTIFICATION = "certification", _("Certification")
    OTHER = "other", _("Other")


@track()
class CredentialType(CodeList):
    """What a credential is: a real estate license, a designation such as GRI, a certification. Layers add their
    own types by data migration."""

    kind = models.CharField(_("kind"), max_length=20, choices=CredentialKind.choices, default=CredentialKind.OTHER)
    description = models.TextField(_("description"), blank=True)
    reminders_before = reminder_days(
        _("reminders before expiry"),
        _("Days before a credential expires on which its holder is reminded, separated by commas (empty: none)."),
        default_reminders_before,
    )
    reminders_after = reminder_days(
        _("reminders after expiry"),
        _("Days after a credential expired on which its holder is reminded, while they hold no valid one."),
        list,
    )

    class Meta(CodeList.Meta):
        verbose_name = _("credential type")
        verbose_name_plural = _("credential types")


class CredentialStatus(models.TextChoices):
    ACTIVE = "active", _("Active")
    PENDING = "pending", _("Pending")
    SUSPENDED = "suspended", _("Suspended")
    REVOKED = "revoked", _("Revoked")
    INACTIVE = "inactive", _("Inactive")


class CredentialSource(models.TextChoices):
    STAFF = "staff", _("Staff entry")
    IMPORT = "import", _("Import")
    SYNC = "sync", _("Outside system")


def valid_on(on: datetime.date) -> Q:
    """Credentials valid on ``on``: active, issued by then (or no issue date) and not expired."""
    return (
        Q(status=CredentialStatus.ACTIVE)
        & (Q(issued_on__isnull=True) | Q(issued_on__lte=on))
        & (Q(expires_on__isnull=True) | Q(expires_on__gte=on))
    )


class CredentialQuerySet(models.QuerySet):
    def valid(self, on: datetime.date | None = None) -> CredentialQuerySet:
        """The credentials valid on ``on`` (default: today where the association is)."""
        return self.filter(valid_on(on or association_today()))


@track()
class Credential(HasCustomFields):
    """One credential one person holds (D-0042). ``source`` says where the record came from; ``checked_at`` and
    ``checked_against`` say when it was last confirmed with the issuer and how (an adapter, or what staff looked
    at)."""

    uuid = models.UUIDField(_("UUID"), default=uuid.uuid4, unique=True, editable=False)
    person = models.ForeignKey(Person, on_delete=models.CASCADE, related_name="credentials", verbose_name=_("person"))
    type = models.ForeignKey(
        CredentialType, on_delete=models.PROTECT, related_name="credentials", verbose_name=_("type")
    )
    issuer = models.ForeignKey(
        Organization,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="credentials_issued",
        verbose_name=_("issuer"),
        help_text=_("The body that issued it, when it is on record as an organization."),
    )
    issuer_name = models.CharField(
        _("issuer name"), max_length=200, blank=True, help_text=_("The issuer's name, when it is not on record.")
    )
    number = models.CharField(_("number"), max_length=100, blank=True)
    region = models.CharField(
        _("region"), max_length=50, blank=True, help_text=_("State, province or region code, for a regional license.")
    )
    issued_on = models.DateField(_("issued"), null=True, blank=True)
    expires_on = models.DateField(_("expires"), null=True, blank=True)
    status = models.CharField(
        _("status"), max_length=20, choices=CredentialStatus.choices, default=CredentialStatus.ACTIVE
    )
    source = models.CharField(
        _("source"), max_length=20, choices=CredentialSource.choices, default=CredentialSource.STAFF
    )
    checked_at = models.DateTimeField(_("last checked"), null=True, blank=True)
    checked_against = models.CharField(
        _("checked against"),
        max_length=200,
        blank=True,
        help_text=_("What it was last checked against: the issuer's register, a document seen."),
    )
    check_note = models.CharField(_("check result"), max_length=500, blank=True)
    created_at = models.DateTimeField(_("created"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated"), auto_now=True)

    objects = CredentialQuerySet.as_manager()

    class Meta(HasCustomFields.Meta):
        verbose_name = _("credential")
        verbose_name_plural = _("credentials")
        ordering = ("person", "type", "pk")
        constraints = (
            models.CheckConstraint(
                condition=Q(expires_on__isnull=True) | Q(issued_on__isnull=True) | Q(expires_on__gte=F("issued_on")),
                name="requirements_credential_dates_in_order",
            ),
        )
        indexes = (
            *HasCustomFields.Meta.indexes,
            models.Index(fields=["type", "number"], name="requirements_cred_number"),
            models.Index(fields=["expires_on"], name="requirements_cred_expires"),
        )

    def __str__(self) -> str:
        return f"{self.type} {self.number}".strip()

    @property
    def issuer_label(self) -> str:
        return self.issuer.name if self.issuer_id else self.issuer_name

    def is_valid(self, on: datetime.date | None = None) -> bool:
        on = on or association_today()
        return (
            self.status == CredentialStatus.ACTIVE
            and (self.issued_on is None or self.issued_on <= on)
            and (self.expires_on is None or self.expires_on >= on)
        )

    def is_expired(self, on: datetime.date | None = None) -> bool:
        return self.expires_on is not None and self.expires_on < (on or association_today())

    def clean(self) -> None:
        super().clean()
        if self.issued_on and self.expires_on and self.expires_on < self.issued_on:
            raise ValidationError({"expires_on": _("The expiry date is before the issue date.")})
        if self.issuer_id and self.issuer_name:
            raise ValidationError({"issuer_name": _("Give the issuer as an organization or as a name, not both.")})


@track()
class EvidenceKind(CodeList):
    """What a piece of evidence is: a course, continuing-education hours, a seminar. Layers add their own kinds
    (NAR's ethics training, say) by data migration."""

    description = models.TextField(_("description"), blank=True)

    class Meta(CodeList.Meta):
        verbose_name = _("evidence kind")
        verbose_name_plural = _("evidence kinds")


class EvidenceSource(models.TextChoices):
    STAFF = "staff", _("Staff entry")
    IMPORT = "import", _("Import")
    SYNC = "sync", _("Outside system")
    MEMBER = "member", _("Member submission")
    EVENT = "event", _("Event attendance")  # made by the events module (v0.4)


class EvidenceStatus(models.TextChoices):
    PENDING = "pending", _("Waiting for approval")
    APPROVED = "approved", _("Approved")
    REJECTED = "rejected", _("Not approved")


def evidence_file_path(instance: Evidence, filename: str) -> str:
    """Files are stored under a random name: the name the member gave may hold personal data, so it is kept in the
    record (``file_name``) only."""
    return f"evidence/{uuid.uuid4().hex}{pathlib.Path(filename).suffix.lower()}"


class EvidenceQuerySet(models.QuerySet):
    def counted(self) -> EvidenceQuerySet:
        """The evidence that counts towards requirements: approved."""
        return self.filter(status=EvidenceStatus.APPROVED)


@track()
class Evidence(models.Model):
    """One record of learning one person did (D-0040). ``source`` says where it came from, ``entered_by`` who
    entered it (a staff member, or the member who submitted it; empty for imports by a job and outside systems),
    ``origin`` what made it (an import run, later an event registration)."""

    uuid = models.UUIDField(_("UUID"), default=uuid.uuid4, unique=True, editable=False)
    person = models.ForeignKey(Person, on_delete=models.CASCADE, related_name="evidence", verbose_name=_("person"))
    kind = models.ForeignKey(EvidenceKind, on_delete=models.PROTECT, related_name="evidence", verbose_name=_("kind"))
    title = models.CharField(_("title"), max_length=200, help_text=_("The course or activity."))
    provider = models.CharField(_("provider"), max_length=200, blank=True, help_text=_("Who gave the course."))
    hours = models.DecimalField(_("hours"), max_digits=6, decimal_places=2, validators=[MinValueValidator(Decimal(0))])
    completed_on = models.DateField(_("completed"))
    source = models.CharField(_("source"), max_length=20, choices=EvidenceSource.choices, default=EvidenceSource.STAFF)
    status = models.CharField(
        _("status"), max_length=20, choices=EvidenceStatus.choices, default=EvidenceStatus.APPROVED
    )
    entered_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name=_("entered by"),
    )
    file = models.FileField(_("file"), upload_to=evidence_file_path, blank=True, max_length=200)
    file_name = models.CharField(_("file name"), max_length=255, blank=True)
    origin_type = models.ForeignKey(
        ContentType, on_delete=models.SET_NULL, null=True, blank=True, related_name="+", verbose_name=_("made by")
    )
    origin_id = models.CharField(_("made by record"), max_length=64, blank=True)
    origin = GenericForeignKey("origin_type", "origin_id")
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name=_("approved or rejected by"),
    )
    decided_at = models.DateTimeField(_("approved or rejected"), null=True, blank=True)
    decision_note = models.TextField(_("note"), blank=True)
    created_at = models.DateTimeField(_("created"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated"), auto_now=True)

    objects = EvidenceQuerySet.as_manager()

    class Meta:
        verbose_name = _("evidence")
        verbose_name_plural = _("evidence")
        ordering = ("person", "-completed_on", "-pk")
        permissions = (("decide_evidence", _("Can approve or reject evidence a member submitted")),)
        constraints = (
            models.CheckConstraint(condition=Q(hours__gte=0), name="requirements_evidence_hours_not_negative"),
        )
        indexes = (
            models.Index(fields=["person", "completed_on"], name="requirements_evid_person"),
            models.Index(fields=["status", "created_at"], name="requirements_evid_status"),
        )

    def __str__(self) -> str:
        return self.title


class CycleKind(models.TextChoices):
    FIXED = "fixed", _("Fixed periods from a start date")
    FROM_JOIN = "from_join", _("Rolling from the join date")
    FROM_COMPLETION = "from_completion", _("Rolling from the last completion")


@track()
class RequirementRule(models.Model):
    """One requirement (D-0039, D-0167): a rule type with its settings, its cycle, an optional new-member window,
    the membership types it applies to and the types whose holders are exempt."""

    code = models.CharField(_("code"), max_length=50, unique=True, validators=[code_validator])
    label = models.CharField(_("label"), max_length=200)
    description = models.TextField(_("description"), blank=True, help_text=_("Shown to members in the portal."))
    active = models.BooleanField(
        _("active"), default=True, help_text=_("An inactive rule is not checked and keeps only its met records.")
    )
    order = models.PositiveIntegerField(_("order"), default=0)
    rule_type = models.CharField(_("rule type"), max_length=50, choices=rules.rule_type_choices)
    hours = models.DecimalField(
        _("hours"), max_digits=6, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(Decimal("0.01"))], help_text=_("For credit hours: the hours needed."),
    )  # fmt: skip
    evidence_kinds = models.ManyToManyField(
        EvidenceKind, blank=True, related_name="requirement_rules", verbose_name=_("evidence kinds"),
        help_text=_("The kinds of evidence that count."),
    )  # fmt: skip
    credential_type = models.ForeignKey(
        CredentialType, on_delete=models.PROTECT, null=True, blank=True, related_name="requirement_rules",
        verbose_name=_("credential type"), help_text=_("For a valid credential: its type."),
    )  # fmt: skip
    region = models.CharField(
        _("region"), max_length=50, blank=True, help_text=_("For a valid credential: the region it must be for.")
    )
    valid_months = models.PositiveSmallIntegerField(
        _("valid for months"), null=True, blank=True, validators=[MinValueValidator(1)],
        help_text=_("For a document on file: how long a document stays valid."),
    )  # fmt: skip
    cycle_kind = models.CharField(_("cycle"), max_length=20, choices=CycleKind.choices, default=CycleKind.FIXED)
    cycle_months = models.PositiveSmallIntegerField(
        _("cycle length in months"), default=12, validators=[MinValueValidator(1), MaxValueValidator(120)]
    )
    cycle_starts_on = models.DateField(
        _("first cycle starts"), null=True, blank=True,
        help_text=_("Fixed periods: the day the first cycle starts; the next ones follow on."),
    )  # fmt: skip
    new_member_days = models.PositiveSmallIntegerField(
        _("new-member window in days"), null=True, blank=True,
        help_text=_("New members have this many days from joining to meet the requirement (empty: no window)."),
    )  # fmt: skip
    window_counts_for_next_cycle = models.BooleanField(
        _("window counts for the next cycle"), default=True,
        help_text=_("What a new member does in the window also counts for the cycle after the one they joined in."),
    )  # fmt: skip
    membership_types = models.ManyToManyField(
        "memberships.MembershipType", blank=True, related_name="requirement_rules",
        verbose_name=_("applies to holders of"),
    )  # fmt: skip
    exempt_types = models.ManyToManyField(
        "memberships.MembershipType", blank=True, related_name="requirement_exemptions",
        verbose_name=_("holders exempt"), help_text=_("Holders of these types are exempt (a life or emeritus type)."),
    )  # fmt: skip
    reminders_before = reminder_days(
        _("reminders before the deadline"),
        _("Days before the deadline on which people who have not met it are reminded, separated by commas."),
        default_reminders_before,
    )
    reminders_after = reminder_days(
        _("reminders after the deadline"),
        _("Days after the deadline on which people who are overdue are reminded, separated by commas."),
        default_reminders_after,
    )
    suspend_after_days = models.PositiveSmallIntegerField(
        _("prepare suspensions after (days)"), null=True, blank=True, validators=[MinValueValidator(1)],
        help_text=_("Days after the deadline on which a batch suspending overdue members is prepared for staff to "
                    "confirm (empty: none)."),
    )  # fmt: skip
    terminate_after_days = models.PositiveSmallIntegerField(
        _("prepare terminations after (days)"), null=True, blank=True, validators=[MinValueValidator(1)],
        help_text=_("Days after the deadline on which a batch terminating overdue members is prepared for staff to "
                    "confirm (empty: none)."),
    )  # fmt: skip
    created_at = models.DateTimeField(_("created"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated"), auto_now=True)

    class Meta:
        verbose_name = _("requirement rule")
        verbose_name_plural = _("requirement rules")
        ordering = ("order", "label")
        constraints = (
            models.CheckConstraint(
                condition=Q(cycle_months__gte=1, cycle_months__lte=120), name="requirements_rule_cycle_months"
            ),
            models.CheckConstraint(
                condition=~Q(cycle_kind="fixed") | Q(cycle_starts_on__isnull=False),
                name="requirements_rule_fixed_cycle_start",
            ),
            models.CheckConstraint(
                condition=Q(suspend_after_days__isnull=True)
                | Q(terminate_after_days__isnull=True)
                | Q(terminate_after_days__gt=F("suspend_after_days")),
                name="requirements_rule_terminate_after_suspend",
            ),
        )

    def __str__(self) -> str:
        return self.label

    @property
    def kind(self) -> rules.RuleType | None:
        return rules.rule_types().get(self.rule_type)

    def clean(self) -> None:
        super().clean()
        kind = self.kind
        if kind is None:
            raise ValidationError({"rule_type": _("This rule type is not available.")})
        errors = {}
        if "hours" in kind.needs and self.hours is None:
            errors["hours"] = _("This rule type needs the hours.")
        if "credential_type" in kind.needs and self.credential_type_id is None:
            errors["credential_type"] = _("This rule type needs a credential type.")
        if "valid_months" in kind.needs and self.valid_months is None:
            errors["valid_months"] = _("This rule type needs how many months a document stays valid.")
        if self.cycle_kind == CycleKind.FIXED and self.cycle_starts_on is None:
            errors["cycle_starts_on"] = _("Fixed cycles need the day the first one starts.")
        suspend, terminate = self.suspend_after_days, self.terminate_after_days
        if suspend and terminate and terminate <= suspend:
            errors["terminate_after_days"] = _("Terminations come after suspensions.")
        if errors:
            raise ValidationError(errors)


@track()
class RequirementExemption(models.Model):
    """One person excused from one rule for a time (D-0039), with the reason and who granted it."""

    person = models.ForeignKey(
        Person, on_delete=models.CASCADE, related_name="requirement_exemptions", verbose_name=_("person")
    )
    rule = models.ForeignKey(
        RequirementRule, on_delete=models.CASCADE, related_name="exemptions", verbose_name=_("requirement")
    )
    reason = models.CharField(_("reason"), max_length=200)
    starts_on = models.DateField(_("from"))
    ends_on = models.DateField(_("until"), null=True, blank=True, help_text=_("Empty: no end."))
    granted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+",
        verbose_name=_("granted by"),
    )  # fmt: skip
    created_at = models.DateTimeField(_("created"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated"), auto_now=True)

    class Meta:
        verbose_name = _("requirement exemption")
        verbose_name_plural = _("requirement exemptions")
        ordering = ("person", "rule", "-starts_on")
        constraints = (
            models.CheckConstraint(
                condition=Q(ends_on__isnull=True) | Q(ends_on__gte=F("starts_on")),
                name="requirements_exemption_dates_in_order",
            ),
        )

    def __str__(self) -> str:
        return str(self.rule)

    def clean(self) -> None:
        super().clean()
        if self.ends_on and self.starts_on and self.ends_on < self.starts_on:
            raise ValidationError({"ends_on": _("The end date is before the start date.")})


class RequirementState(models.TextChoices):
    MET = "met", _("Met")
    DUE = "due", _("Due")
    OVERDUE = "overdue", _("Overdue")
    EXEMPT = "exempt", _("Exempt")


class RequirementStatus(models.Model):
    """The stored status of one person, rule and cycle (D-0039): written only by ``engine.recalculate``, read by
    reports, the work queue, the member page and the portal. Not in the change history: it is worked out from
    records that are."""

    person = models.ForeignKey(
        Person, on_delete=models.CASCADE, related_name="requirement_statuses", verbose_name=_("person")
    )
    rule = models.ForeignKey(
        RequirementRule, on_delete=models.CASCADE, related_name="statuses", verbose_name=_("requirement")
    )
    cycle_start = models.DateField(_("cycle starts"))
    cycle_end = models.DateField(_("cycle ends"))
    deadline = models.DateField(_("deadline"))
    state = models.CharField(_("status"), max_length=20, choices=RequirementState.choices)
    met_on = models.DateField(_("met on"), null=True, blank=True)
    progress = models.DecimalField(_("hours so far"), max_digits=8, decimal_places=2, null=True, blank=True)
    calculated_at = models.DateTimeField(_("calculated"), auto_now=True)

    class Meta:
        verbose_name = _("requirement status")
        verbose_name_plural = _("requirement statuses")
        ordering = ("person", "rule", "-cycle_start")
        constraints = (
            models.UniqueConstraint(fields=["person", "rule", "cycle_start"], name="requirements_status_one_per_cycle"),
        )
        indexes = (models.Index(fields=["state", "deadline"], name="requirements_status_state"),)

    def __str__(self) -> str:
        return f"{self.rule} {self.cycle_start} to {self.cycle_end}"


class Reminder(models.Model):
    """One reminder sent (D-0041, D-0168): about a requirement (``rule``, with the cycle's deadline) or a credential
    (``credential``, with its expiry date), ``offset`` days from that date (negative: before it). It is written once,
    so the same reminder is never sent twice; ``message`` is empty when none could be sent (no email address)."""

    person = models.ForeignKey(Person, on_delete=models.CASCADE, related_name="reminders", verbose_name=_("person"))
    rule = models.ForeignKey(
        RequirementRule, on_delete=models.CASCADE, null=True, blank=True, related_name="reminders",
        verbose_name=_("requirement"),
    )  # fmt: skip
    credential = models.ForeignKey(
        Credential, on_delete=models.CASCADE, null=True, blank=True, related_name="reminders",
        verbose_name=_("credential"),
    )  # fmt: skip
    due_on = models.DateField(_("deadline or expiry"))
    offset = models.SmallIntegerField(_("days from it"), help_text=_("Negative: before the date."))
    message = models.ForeignKey(
        "notifications.Message", on_delete=models.SET_NULL, null=True, blank=True, related_name="+",
        verbose_name=_("message"),
    )  # fmt: skip
    created_at = models.DateTimeField(_("sent"), auto_now_add=True)

    class Meta:
        verbose_name = _("reminder")
        verbose_name_plural = _("reminders")
        ordering = ("-created_at", "-pk")
        constraints = (
            models.CheckConstraint(
                condition=Q(rule__isnull=True) ^ Q(credential__isnull=True), name="requirements_reminder_about_one"
            ),
            models.UniqueConstraint(
                fields=["person", "rule", "due_on", "offset"], condition=Q(rule__isnull=False),
                name="requirements_reminder_rule_once",
            ),
            models.UniqueConstraint(
                fields=["credential", "due_on", "offset"], condition=Q(credential__isnull=False),
                name="requirements_reminder_credential_once",
            ),
        )  # fmt: skip

    def __str__(self) -> str:
        return f"{self.rule or self.credential} {self.offset:+d}"


class SanctionAction(models.TextChoices):
    SUSPEND = "suspend", _("Suspend")
    TERMINATE = "terminate", _("Terminate")


class Sanction(models.Model):
    """One sanction prepared (D-0041, D-0168): a person overdue on a rule's cycle, put in a membership batch to be
    suspended or terminated on ``sanction_on``. Written once per person, rule, cycle and action, so staff who take
    someone out of a batch, or cancel it, do not see them again the next night. ``batch`` is empty when the person
    had no membership that could make the move."""

    person = models.ForeignKey(Person, on_delete=models.CASCADE, related_name="sanctions", verbose_name=_("person"))
    rule = models.ForeignKey(
        RequirementRule, on_delete=models.CASCADE, related_name="sanctions", verbose_name=_("requirement")
    )
    cycle_start = models.DateField(_("cycle starts"))
    deadline = models.DateField(_("deadline"))
    action = models.CharField(_("action"), max_length=20, choices=SanctionAction.choices)
    sanction_on = models.DateField(_("takes effect"))
    batch = models.ForeignKey(
        MembershipBatch, on_delete=models.SET_NULL, null=True, blank=True, related_name="sanctions",
        verbose_name=_("batch"),
    )  # fmt: skip
    created_at = models.DateTimeField(_("prepared"), auto_now_add=True)

    class Meta:
        verbose_name = _("sanction")
        verbose_name_plural = _("sanctions")
        ordering = ("-created_at", "-pk")
        constraints = (
            models.UniqueConstraint(
                fields=["person", "rule", "cycle_start", "action"], name="requirements_sanction_once"
            ),
        )

    def __str__(self) -> str:
        return f"{self.rule} {self.get_action_display()}"
