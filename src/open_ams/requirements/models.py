# SPDX-License-Identifier: AGPL-3.0-or-later
"""Credentials (D-0042, D-0165): licenses, designations and certifications a person holds.

The type is a code list staff may change; each type has a fixed kind (license, designation, certification, other)
that reports group on. The stored status is what the issuer says (active, suspended...); whether a credential has
expired is worked out from its expiry date, never stored, so nothing has to run at midnight to keep it true. A
credential is **valid on a day** when it is active and the day falls between its issue and expiry dates (either
may be open).
"""

import datetime
import uuid

from django.core.exceptions import ValidationError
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
