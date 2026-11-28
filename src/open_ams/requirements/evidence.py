# SPDX-License-Identifier: AGPL-3.0-or-later
"""Evidence of learning (D-0040, D-0166): record it, take a member's submission, approve or reject it.

- ``record`` (staff, an import, a layer's outside sync; the events module later) makes approved evidence with its
  source, who entered it and what made it (``origin``).
- ``submit`` (a member in the portal) makes **pending** evidence with a file and sends the "received" message; it
  counts only once staff ``approve`` it. ``reject`` keeps the record, marked not approved, with the staff note.
- ``check_file`` accepts PDF, JPEG and PNG files up to ``EVIDENCE_MAX_UPLOAD_MB``, by their first bytes as well as
  their name. Files are stored through Django's default storage under a random name; they are served only by the
  permission-checked views (never by the proxy) and removed with their record.

Log lines carry ids only (D-0099).
"""

import datetime
import logging
from decimal import Decimal
from typing import Any

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import UploadedFile
from django.db import models, transaction
from django.db.models.signals import post_delete
from django.dispatch import receiver
from django.http import FileResponse
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from open_ams.people.models import Person
from open_ams.requirements.models import Evidence, EvidenceKind, EvidenceSource, EvidenceStatus

log = logging.getLogger(__name__)

# Accepted files: suffix -> the bytes such a file starts with.
FILE_TYPES = {
    ".pdf": (b"%PDF-",),
    ".jpg": (b"\xff\xd8\xff",),
    ".jpeg": (b"\xff\xd8\xff",),
    ".png": (b"\x89PNG\r\n\x1a\n",),
}
CONTENT_TYPES = {".pdf": "application/pdf", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png"}


def check_file(upload: UploadedFile) -> None:
    """Refuse a file that is too big or is not a PDF, JPEG or PNG (by name and by content)."""
    limit = settings.EVIDENCE_MAX_UPLOAD_MB
    if upload.size is None or upload.size > limit * 1024 * 1024:
        raise ValidationError(_("The file is larger than %(limit)d MB.") % {"limit": limit}, code="too_big")
    suffix = "." + upload.name.rsplit(".", 1)[-1].lower() if "." in upload.name else ""
    starts = FILE_TYPES.get(suffix)
    upload.seek(0)
    head = upload.read(16)
    upload.seek(0)
    if not starts or not any(head.startswith(s) for s in starts):
        raise ValidationError(_("Send a PDF, JPEG or PNG file."), code="file_type")


def record(
    person: Person,
    *,
    kind: EvidenceKind,
    title: str,
    hours: Decimal,
    completed_on: datetime.date,
    provider: str = "",
    source: str = EvidenceSource.STAFF,
    by: Any = None,
    file: UploadedFile | None = None,
    origin: models.Model | None = None,
) -> Evidence:
    """Approved evidence entered by staff, an import or an outside system."""
    if source == EvidenceSource.MEMBER:
        raise ValueError("a member's submission goes through submit()")
    evidence = Evidence(
        person=person, kind=kind, title=title, hours=hours, completed_on=completed_on, provider=provider,
        source=source, status=EvidenceStatus.APPROVED, entered_by=_user(by),
    )  # fmt: skip
    if origin is not None:  # assigning None would null origin_id, which is a blank string when unset
        evidence.origin = origin
    _attach(evidence, file)
    evidence.full_clean()
    evidence.save()
    log.info("evidence recorded", extra={"fields": {"evidence": evidence.pk, "source": source}})
    return evidence


def submit(
    person: Person,
    *,
    kind: EvidenceKind,
    title: str,
    hours: Decimal,
    completed_on: datetime.date,
    file: UploadedFile,
    provider: str = "",
    by: Any = None,
) -> Evidence:
    """A member's own evidence of an outside course, with its file: pending until staff approve it."""
    if not file:
        raise ValidationError({"file": _("Attach the certificate or a record of the course.")})
    evidence = Evidence(
        person=person, kind=kind, title=title, hours=hours, completed_on=completed_on, provider=provider,
        source=EvidenceSource.MEMBER, status=EvidenceStatus.PENDING, entered_by=_user(by),
    )  # fmt: skip
    _attach(evidence, file)
    with transaction.atomic():
        evidence.full_clean()
        evidence.save()
        _tell(evidence, "requirements.evidence_received")
    log.info("evidence submitted", extra={"fields": {"evidence": evidence.pk}})
    return evidence


def approve(evidence: Evidence, *, by: Any, note: str = "") -> Evidence:
    return _decide(evidence, EvidenceStatus.APPROVED, by, note, "requirements.evidence_approved")


def reject(evidence: Evidence, *, by: Any, note: str = "") -> Evidence:
    return _decide(evidence, EvidenceStatus.REJECTED, by, note, "requirements.evidence_rejected")


def _decide(evidence: Evidence, status: str, by: Any, note: str, kind: str) -> Evidence:
    if by is None or not by.pk:
        raise ValidationError(_("A staff member approves or rejects evidence."))
    with transaction.atomic():
        evidence = Evidence.objects.select_for_update().get(pk=evidence.pk)
        if evidence.status != EvidenceStatus.PENDING:
            raise ValidationError(_("Only evidence waiting for approval can be approved or rejected."))
        evidence.status, evidence.decided_by, evidence.decided_at = status, by, timezone.now()
        evidence.decision_note = note
        evidence.save(update_fields=["status", "decided_by", "decided_at", "decision_note", "updated_at"])
        _tell(evidence, kind)
    log.info("evidence decided", extra={"fields": {"evidence": evidence.pk, "status": status}})
    return evidence


def replace_file(evidence: Evidence, file: UploadedFile | None) -> None:
    """Attach ``file`` in place of the current one (``None`` removes it); the old file goes once the change is
    committed."""
    old = evidence.file.name if evidence.file else ""
    evidence.file, evidence.file_name = "", ""
    _attach(evidence, file)
    if old:
        transaction.on_commit(lambda: Evidence.file.field.storage.delete(old))


def _attach(evidence: Evidence, file: UploadedFile | None) -> None:
    if file:
        check_file(file)
        evidence.file = file
        evidence.file_name = file.name[-255:]


def _user(by: Any) -> Any:
    """The user behind ``by`` (a user or a permission subject), when it is a real person."""
    user = getattr(by, "user", by)
    return user if user is not None and getattr(user, "pk", None) else None


def _tell(evidence: Evidence, kind: str) -> None:
    from open_ams.notifications import NoAddress, send

    try:
        send(kind, to=evidence.person, data={"title": evidence.title})
    except NoAddress:
        log.info("no email address for an evidence message", extra={"fields": {"evidence": evidence.pk}})


def file_response(found: Evidence) -> FileResponse:
    """The evidence's file as a download, never shown inline (it is what someone sent us), and never cached."""
    suffix = "." + found.file.name.rsplit(".", 1)[-1].lower()
    response = FileResponse(
        found.file.open("rb"),
        as_attachment=True,
        filename=found.file_name or f"evidence{suffix}",
        content_type=CONTENT_TYPES.get(suffix, "application/octet-stream"),
    )
    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "private, no-store"
    return response


@receiver(post_delete, sender=Evidence, dispatch_uid="open_ams.requirements.evidence_file")
def _remove_file(sender: type[Evidence], instance: Evidence, **kwargs: Any) -> None:
    if instance.file:
        name, storage = instance.file.name, instance.file.storage
        transaction.on_commit(lambda: storage.delete(name))
