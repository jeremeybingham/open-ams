# SPDX-License-Identifier: AGPL-3.0-or-later
"""People, organizations, the relationships between them and their contact points (D-0021, D-0027, D-0033).

Names and other text have no length limits from outside systems; a layer checks those only when it sends data out
(D-0027). Integer keys inside, a UUID on records that leave the system (D-0021).
"""

import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q
from django.db.models.functions import Lower
from django.utils.translation import gettext_lazy as _

from open_ams.core.models import CodeList, HasCustomFields, code_validator
from open_ams.history import track

# --- code lists (D-0033) ---


@track()
class RelationshipRole(CodeList):
    """What a person is to an organization: employee, owner, office manager... Layers add their own (broker of
    record, designated REALTOR®) by data migration."""

    class Meta(CodeList.Meta):
        verbose_name = _("relationship role")
        verbose_name_plural = _("relationship roles")


class ContactKind(models.TextChoices):
    EMAIL = "email", _("Email address")
    PHONE = "phone", _("Phone")
    ADDRESS = "address", _("Address")


@track()
class ContactType(CodeList):
    """The type of an email address, phone or address: home, business, mobile, mailing..."""

    code = models.CharField(_("code"), max_length=50, validators=[code_validator])  # unique per kind
    kind = models.CharField(_("used for"), max_length=10, choices=ContactKind.choices)

    class Meta(CodeList.Meta):
        verbose_name = _("contact type")
        verbose_name_plural = _("contact types")
        ordering = ("kind", "order", "label")
        constraints = (models.UniqueConstraint(fields=["kind", "code"], name="people_contacttype_unique_code"),)


# --- records ---


@track()
class Person(HasCustomFields):
    """A person, member or not. At most one login account (D-0031); many persons never log in."""

    uuid = models.UUIDField(_("UUID"), default=uuid.uuid4, unique=True, editable=False)
    member_number = models.CharField(
        _("member number"), null=True, blank=True, unique=True, help_text=_("The readable number members quote.")
    )
    prefix = models.CharField(_("prefix"), blank=True)
    given_name = models.CharField(_("given name"), blank=True)
    middle_name = models.CharField(_("middle name"), blank=True)
    family_name = models.CharField(_("family name"), blank=True)
    suffix = models.CharField(_("suffix"), blank=True)
    preferred_name = models.CharField(_("preferred name"), blank=True, help_text=_("The name the person goes by."))
    birth_date = models.DateField(_("birth date"), null=True, blank=True)
    account = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="person",
        verbose_name=_("login account"),
    )
    created_at = models.DateTimeField(_("created"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated"), auto_now=True)

    class Meta(HasCustomFields.Meta):
        verbose_name = _("person")
        verbose_name_plural = _("people")
        ordering = ("family_name", "given_name", "pk")
        permissions = (("merge_person", _("Can merge duplicate people")),)
        constraints = (
            models.CheckConstraint(condition=~Q(given_name="", family_name=""), name="people_person_has_a_name"),
            models.CheckConstraint(condition=~Q(member_number=""), name="people_person_member_number_not_blank"),
        )
        indexes = (
            *HasCustomFields.Meta.indexes,
            models.Index(Lower("family_name"), Lower("given_name"), name="people_person_name"),
        )

    def __str__(self) -> str:
        return self.display_name

    @property
    def display_name(self) -> str:
        given = self.preferred_name or self.given_name
        return " ".join(part for part in (given, self.family_name) if part)

    def clean(self) -> None:
        super().clean()
        if self.member_number == "":
            self.member_number = None
        if not (self.given_name or self.family_name):
            raise ValidationError(_("Enter a given name or a family name."))


@track()
class Organization(HasCustomFields):
    """A company, an office, an association or another body. A branch points to its main office (``parent``);
    associations form the federation by their parents (national, state, local)."""

    class Kind(models.TextChoices):
        COMPANY = "company", _("Company")
        OFFICE = "office", _("Office")
        ASSOCIATION = "association", _("Association")
        OTHER = "other", _("Other")

    uuid = models.UUIDField(_("UUID"), default=uuid.uuid4, unique=True, editable=False)
    name = models.CharField(_("name"))
    kind = models.CharField(_("kind"), max_length=20, choices=Kind.choices, default=Kind.COMPANY)
    parent = models.ForeignKey(
        "self",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="children",
        verbose_name=_("parent organization"),
    )
    website = models.URLField(_("website"), blank=True, max_length=300)
    created_at = models.DateTimeField(_("created"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated"), auto_now=True)

    class Meta(HasCustomFields.Meta):
        verbose_name = _("organization")
        verbose_name_plural = _("organizations")
        ordering = ("name", "pk")
        constraints = (
            models.CheckConstraint(condition=~Q(name=""), name="people_organization_has_a_name"),
            models.CheckConstraint(condition=~Q(parent=F("pk")), name="people_organization_not_own_parent"),
        )
        indexes = (*HasCustomFields.Meta.indexes, models.Index(Lower("name"), name="people_organization_name"))

    def __str__(self) -> str:
        return self.name

    def clean(self) -> None:
        super().clean()
        seen = {self.pk} if self.pk else set()
        parent = self.parent
        while parent is not None:
            if parent.pk in seen or parent is self:
                raise ValidationError({"parent": _("An organization cannot be its own parent, directly or not.")})
            seen.add(parent.pk)
            parent = parent.parent
        # Federation (D-0029): an association's parent is the association above it (local, state, national).
        if self.kind == self.Kind.ASSOCIATION and self.parent is not None and self.parent.kind != self.Kind.ASSOCIATION:
            raise ValidationError({"parent": _("An association's parent must be an association.")})


@track()
class Relationship(models.Model):
    """A person's role at an organization over time. A move ends one relationship and starts another; past ones
    stay. ``is_primary`` marks the person's main organization; a person has one current primary relationship."""

    person = models.ForeignKey(Person, on_delete=models.CASCADE, related_name="relationships", verbose_name=_("person"))
    organization = models.ForeignKey(
        Organization, on_delete=models.CASCADE, related_name="relationships", verbose_name=_("organization")
    )
    role = models.ForeignKey(
        RelationshipRole, on_delete=models.PROTECT, related_name="relationships", verbose_name=_("role")
    )
    start_date = models.DateField(_("start date"), null=True, blank=True)
    end_date = models.DateField(_("end date"), null=True, blank=True)
    is_primary = models.BooleanField(_("primary"), default=False)
    created_at = models.DateTimeField(_("created"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated"), auto_now=True)

    class Meta:
        verbose_name = _("relationship")
        verbose_name_plural = _("relationships")
        ordering = ("-start_date", "pk")
        constraints = (
            models.CheckConstraint(
                condition=Q(end_date__isnull=True) | Q(start_date__isnull=True) | Q(end_date__gte=F("start_date")),
                name="people_relationship_dates_in_order",
            ),
            models.UniqueConstraint(
                fields=["person"],
                condition=Q(is_primary=True, end_date__isnull=True),
                name="people_relationship_one_current_primary",
            ),
        )

    def __str__(self) -> str:
        return f"{self.role} ({self.organization})"

    def clean(self) -> None:
        super().clean()
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValidationError({"end_date": _("The end date is before the start date.")})


# --- contact points ---


def owner_fields(related_name: str) -> tuple[models.ForeignKey, models.ForeignKey]:
    """The person and organization keys of one kind of contact point; exactly one is set."""
    return (
        models.ForeignKey(
            Person, on_delete=models.CASCADE, null=True, blank=True, related_name=related_name, verbose_name=_("person")
        ),
        models.ForeignKey(
            Organization,
            on_delete=models.CASCADE,
            null=True,
            blank=True,
            related_name=related_name,
            verbose_name=_("organization"),
        ),
    )


class ContactPoint(models.Model):
    """An email address, phone or address of a person or an organization: exactly one owner (a database check), a
    type, and at most one preferred row per owner and type (a partial unique index)."""

    KIND: str = ""

    # Each kind declares its owner fields with ``owner_fields()``, so the reverse names read well
    # (``person.email_addresses``).
    person: models.ForeignKey
    organization: models.ForeignKey
    # API clients name a contact point by its UUID to change or remove it (#181).
    uuid = models.UUIDField(_("UUID"), default=uuid.uuid4, unique=True, editable=False)
    type = models.ForeignKey(ContactType, on_delete=models.PROTECT, related_name="+", verbose_name=_("type"))
    is_preferred = models.BooleanField(_("preferred"), default=False)
    created_at = models.DateTimeField(_("created"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated"), auto_now=True)

    class Meta:
        abstract = True
        ordering = ("-is_preferred", "pk")
        constraints = (
            models.CheckConstraint(
                condition=Q(person__isnull=False, organization__isnull=True)
                | Q(person__isnull=True, organization__isnull=False),
                name="%(app_label)s_%(class)s_one_owner",
            ),
            models.UniqueConstraint(
                fields=["person", "type"],
                condition=Q(is_preferred=True, person__isnull=False),
                name="%(app_label)s_%(class)s_one_preferred_per_person",
            ),
            models.UniqueConstraint(
                fields=["organization", "type"],
                condition=Q(is_preferred=True, organization__isnull=False),
                name="%(app_label)s_%(class)s_one_preferred_per_organization",
            ),
        )

    @property
    def owner(self) -> Person | Organization | None:
        return self.person or self.organization

    def clean(self) -> None:
        super().clean()
        if (self.person_id is None) == (self.organization_id is None):
            raise ValidationError(_("A contact point belongs to a person or to an organization, not both."))
        if self.type_id is not None and self.type.kind != self.KIND:
            raise ValidationError({"type": _("This type is not for this kind of contact point.")})


@track()
class EmailAddress(ContactPoint):
    KIND = ContactKind.EMAIL
    person, organization = owner_fields("email_addresses")

    email = models.EmailField(_("email address"))

    class Meta(ContactPoint.Meta):
        verbose_name = _("email address")
        verbose_name_plural = _("email addresses")
        indexes = (models.Index(Lower("email"), name="people_emailaddress_email"),)

    def __str__(self) -> str:
        return self.email


@track()
class Phone(ContactPoint):
    KIND = ContactKind.PHONE
    person, organization = owner_fields("phones")

    number = models.CharField(_("number"), help_text=_("As written, with the country code if outside the country."))
    extension = models.CharField(_("extension"), blank=True)
    no_calls = models.BooleanField(_("no calls"), default=False)
    no_texts = models.BooleanField(_("no text messages"), default=False)

    class Meta(ContactPoint.Meta):
        verbose_name = _("phone")
        verbose_name_plural = _("phones")

    def __str__(self) -> str:
        return self.number


@track()
class Address(ContactPoint):
    """A postal address in any country (D-0014): free lines, then the parts some countries use."""

    KIND = ContactKind.ADDRESS
    person, organization = owner_fields("addresses")

    line1 = models.CharField(_("address line 1"))
    line2 = models.CharField(_("address line 2"), blank=True)
    line3 = models.CharField(_("address line 3"), blank=True)
    locality = models.CharField(_("city or town"), blank=True)
    region = models.CharField(_("state, province or region"), blank=True)
    postal_code = models.CharField(_("postal code"), blank=True)
    country = models.CharField(_("country"), max_length=2, blank=True, help_text=_("ISO 3166 two-letter code."))
    no_mail = models.BooleanField(_("no mail"), default=False)

    class Meta(ContactPoint.Meta):
        verbose_name = _("address")
        verbose_name_plural = _("addresses")

    def __str__(self) -> str:
        return ", ".join(part for part in (self.line1, self.locality, self.region, self.postal_code) if part)


@track()
class ThisAssociation(models.Model):
    """The association this install serves (D-0206): one row at most, set by the first-run setup or from the
    environment. ``OPEN_AMS_ASSOCIATION``, when set, overrides it (``open_ams.people.federation``)."""

    organization = models.ForeignKey(
        Organization, on_delete=models.PROTECT, related_name="+", verbose_name=_("association")
    )
    updated_at = models.DateTimeField(_("updated"), auto_now=True)

    class Meta:
        verbose_name = _("this install's association")
        constraints = (models.CheckConstraint(condition=Q(pk=1), name="people_thisassociation_one_row"),)

    def __str__(self) -> str:
        return str(self.organization)


# --- duplicates and merges (D-0030, D-0135) ---


class DuplicatePair(models.Model):
    """Two people the matching rules think may be one (``duplicates.py``). Staff merge them or dismiss the pair; a
    dismissed pair is not flagged again. ``person_a`` is the one with the lower key."""

    class Status(models.TextChoices):
        OPEN = "open", _("Open")
        DISMISSED = "dismissed", _("Not duplicates")

    # Hidden reverse names: the merge deletes the pairs of the merged person instead of moving them.
    person_a = models.ForeignKey(Person, on_delete=models.CASCADE, related_name="+", verbose_name=_("first person"))
    person_b = models.ForeignKey(Person, on_delete=models.CASCADE, related_name="+", verbose_name=_("second person"))
    similar_name = models.BooleanField(_("similar name"), default=False)
    same_email = models.BooleanField(_("same email address"), default=False)
    same_phone = models.BooleanField(_("same phone"), default=False)
    name_similarity = models.DecimalField(_("name similarity"), max_digits=4, decimal_places=3, null=True, blank=True)
    status = models.CharField(_("status"), max_length=10, choices=Status.choices, default=Status.OPEN)
    found_at = models.DateTimeField(_("found"), auto_now_add=True)
    decided_at = models.DateTimeField(_("decided"), null=True, blank=True)
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name=_("decided by"),
    )

    class Meta:
        verbose_name = _("possible duplicate")
        verbose_name_plural = _("possible duplicates")
        ordering = ("-found_at", "pk")
        constraints = (
            models.UniqueConstraint(fields=["person_a", "person_b"], name="people_duplicatepair_unique_pair"),
            models.CheckConstraint(condition=Q(person_a__lt=F("person_b")), name="people_duplicatepair_ordered"),
        )
        indexes = (models.Index(fields=["status"], name="people_duplicatepair_status"),)

    def __str__(self) -> str:
        return f"{self.person_a} / {self.person_b}"


class PersonMerge(models.Model):
    """One merge: who and when, the survivor, the merged person's former key and UUID, and which values were taken
    from the merged person. The merged UUID redirects to the survivor (``merge.resolve_person``); when the survivor
    is merged in turn, its merge records move to the new survivor, so a redirect never takes more than one step."""

    survivor = models.ForeignKey(Person, on_delete=models.PROTECT, related_name="merges", verbose_name=_("survivor"))
    merged_uuid = models.UUIDField(_("merged UUID"), unique=True)
    merged_pk = models.BigIntegerField(_("merged key"), unique=True)
    taken = models.JSONField(
        _("values taken"), default=list, blank=True, help_text=_("The fields whose value came from the merged person.")
    )
    dropped = models.JSONField(
        _("repeats dropped"),
        default=list,
        blank=True,
        help_text=_("Contact points the survivor already had, by kind and UUID."),
    )
    merged_at = models.DateTimeField(_("merged"), auto_now_add=True)
    merged_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name=_("merged by"),
    )

    class Meta:
        verbose_name = _("merge")
        verbose_name_plural = _("merges")
        ordering = ("-merged_at", "pk")

    def __str__(self) -> str:
        return str(self.merged_uuid)
