# SPDX-License-Identifier: AGPL-3.0-or-later
"""Issued documents and the batches that make them (D-0043, D-0169).

A ``Document`` is kept as issued: the PDF file, the name and title printed on it, its kind, the day and its check
code. It is never changed afterwards, only withdrawn (``withdrawn_at``, with who and why). The key of the offer it
came from (``offer_key``) lets a member who asks twice on one day get the same document back.

A ``DocumentBatch`` is one staff request: a kind and the membership types whose members get it. A job issues the
documents and joins them into one PDF for printing (``file``).
"""

import secrets
import uuid

from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _

from open_ams.documents import registry
from open_ams.history import track
from open_ams.memberships.models import MembershipType
from open_ams.people.models import Person

# Check codes: 12 characters without the ones people mix up (0/O, 1/I/L), shown in groups of four.
CODE_ALPHABET = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"
CODE_LENGTH = 12


def new_check_code() -> str:
    return "".join(secrets.choice(CODE_ALPHABET) for _ in range(CODE_LENGTH))


def normalize_code(text: str) -> str:
    """What someone typed, as stored: capitals, without spaces and dashes."""
    return "".join(c for c in text.upper() if c.isalnum())[:40]


def document_file_path(instance: Document, filename: str) -> str:
    return f"issued/{uuid.uuid4().hex}.pdf"


def batch_file_path(instance: DocumentBatch, filename: str) -> str:
    return f"issued/batches/{uuid.uuid4().hex}.pdf"


class BatchState(models.TextChoices):
    QUEUED = "queued", _("Waiting")
    RUNNING = "running", _("Running")
    DONE = "done", _("Done")
    FAILED = "failed", _("Failed")


class DocumentBatch(models.Model):
    """Documents of one kind for the members of some membership types, made by a background job."""

    kind = models.CharField(_("kind"), max_length=50, choices=registry.kind_choices)
    title = models.CharField(_("title"), max_length=200)
    membership_types = models.ManyToManyField(
        MembershipType, related_name="+", verbose_name=_("membership types"),
        help_text=_("Active members of these types, with this association, get the document."),
    )  # fmt: skip
    state = models.CharField(_("state"), max_length=20, choices=BatchState.choices, default=BatchState.QUEUED)
    issued = models.PositiveIntegerField(_("documents"), default=0)
    skipped = models.PositiveIntegerField(
        _("people skipped"), default=0, help_text=_("Members who could not get the document (not in good standing...).")
    )
    file = models.FileField(_("file"), upload_to=batch_file_path, blank=True, max_length=200)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+",
        verbose_name=_("requested by"),
    )  # fmt: skip
    created_at = models.DateTimeField(_("requested"), auto_now_add=True)
    finished_at = models.DateTimeField(_("finished"), null=True, blank=True)

    class Meta:
        verbose_name = _("document batch")
        verbose_name_plural = _("document batches")
        ordering = ("-created_at", "-pk")

    def __str__(self) -> str:
        return self.title


@track()
class Document(models.Model):
    uuid = models.UUIDField(_("UUID"), default=uuid.uuid4, unique=True, editable=False)
    kind = models.CharField(_("kind"), max_length=50, choices=registry.kind_choices)
    person = models.ForeignKey(Person, on_delete=models.CASCADE, related_name="documents", verbose_name=_("person"))
    offer_key = models.CharField(_("about"), max_length=100, blank=True)
    name = models.CharField(_("name on the document"), max_length=300)
    title = models.CharField(_("title"), max_length=300)
    issued_on = models.DateField(_("issued"))
    check_code = models.CharField(_("check code"), max_length=40, unique=True, default=new_check_code, editable=False)
    file = models.FileField(_("file"), upload_to=document_file_path, max_length=200)
    batch = models.ForeignKey(
        DocumentBatch, on_delete=models.SET_NULL, null=True, blank=True, related_name="documents",
        verbose_name=_("batch"),
    )  # fmt: skip
    issued_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+",
        verbose_name=_("issued by"),
    )  # fmt: skip
    withdrawn_at = models.DateTimeField(_("withdrawn"), null=True, blank=True)
    withdrawn_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+",
        verbose_name=_("withdrawn by"),
    )  # fmt: skip
    withdrawn_reason = models.CharField(_("why withdrawn"), max_length=300, blank=True)
    created_at = models.DateTimeField(_("created"), auto_now_add=True)

    class Meta:
        verbose_name = _("document")
        verbose_name_plural = _("documents")
        ordering = ("-issued_on", "-pk")
        permissions = (("withdraw_document", _("Can withdraw an issued document")),)
        indexes = (models.Index(fields=("person", "kind", "offer_key", "issued_on")),)

    def __str__(self) -> str:
        return self.title

    @property
    def valid(self) -> bool:
        return self.withdrawn_at is None

    @property
    def code_display(self) -> str:
        code = self.check_code
        return "-".join(code[i : i + 4] for i in range(0, len(code), 4))

    def kind_label(self) -> str:
        kind = registry.get_kind(self.kind)
        return str(kind.label) if kind else self.kind
