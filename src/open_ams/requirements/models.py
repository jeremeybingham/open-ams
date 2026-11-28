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
"""

import datetime
import pathlib
import uuid
from decimal import Decimal

from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import F, Q
from django.utils.translation import gettext_lazy as _

from open_ams.core.models import CodeList, HasCustomFields
from open_ams.groups.models import association_today
from open_ams.history import track
from open_ams.people.models import Organization, Person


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
