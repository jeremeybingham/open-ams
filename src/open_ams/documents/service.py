# SPDX-License-Identifier: AGPL-3.0-or-later
"""Issuing documents (D-0043, D-0169).

- ``issue(kind, person, offer_key, by=...)`` checks that the kind still offers that document to the person today,
  renders its template to PDF and stores it with a new check code. Asking again on the same day for the same
  document gives back the one already issued (unless it was withdrawn).
- ``withdraw(document, reason, by=...)`` marks a document issued in error: the check page then says it is not valid.
- ``run_batch(batch)`` (the batch job) issues the kind's current offers to the active members of the batch's types
  with this association, within the requester's record scope, and joins the PDFs into one file for printing.
- Templates are rendered by WeasyPrint with nothing fetched from outside (no network, no files): styles live in the
  template. The paper size is ``OPEN_AMS_PAPER_SIZE``.

Log lines carry ids and counts only (D-0099).
"""

import datetime
import io
import logging
from typing import Any

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.db import transaction
from django.db.models.signals import post_delete
from django.dispatch import receiver
from django.http import FileResponse
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _

from open_ams.documents import registry
from open_ams.documents.models import BatchState, Document, DocumentBatch
from open_ams.memberships.models import Membership, Status, association_today
from open_ams.people.federation import this_association
from open_ams.people.models import Person
from open_ams.permissions import scoped, staff

log = logging.getLogger(__name__)


def check_url(code: str = "", base_url: str = "") -> str:
    """The public check page's address, for printing: from ``base_url`` (the request's), else ``OPEN_AMS_BASE_URL``."""
    base = (base_url or settings.WAGTAILADMIN_BASE_URL or "").rstrip("/")
    return base + (reverse("documents_check:code", args=[code]) if code else reverse("documents_check:form"))


def association_name() -> str:
    association = this_association()
    return association.name if association is not None else settings.SITE_NAME


def _refuse_fetch(url: str, *args: Any, **kwargs: Any) -> Any:
    raise ValueError("documents fetch nothing from outside their template")


def render_pdf(template: str, context: dict[str, Any]) -> bytes:
    from weasyprint import HTML

    html = render_to_string(template, {"paper_size": settings.PAPER_SIZE, **context})
    return HTML(string=html, url_fetcher=_refuse_fetch).write_pdf()


def _offer(kind: registry.DocumentKind, person: Person, key: str, on: datetime.date) -> registry.Offer | None:
    return next((o for o in kind.offers(person, on) if o.key == key), None)


def _user(by: Any) -> Any:
    user = getattr(by, "user", by)
    return user if user is not None and getattr(user, "pk", None) else None


def issue(
    kind_key: str, person: Person, offer_key: str = "", *, by: Any = None, batch: DocumentBatch | None = None,
    on: datetime.date | None = None, base_url: str = "",
) -> Document:  # fmt: skip
    """Issue (or give back today's copy of) one document; ``ValidationError`` when the kind does not offer it."""
    kind = registry.get_kind(kind_key)
    if kind is None:
        raise ValidationError(_("There is no such document."), code="unknown_kind")
    on = on or association_today()
    offer = _offer(kind, person, offer_key, on)
    if offer is None:
        raise ValidationError(_("This document cannot be issued now."), code="not_offered")
    same = Document.objects.filter(
        person=person, kind=kind.key, offer_key=offer_key, issued_on=on, withdrawn_at__isnull=True
    ).first()
    if same is not None:
        return same
    document = Document(
        kind=kind.key, person=person, offer_key=offer_key, name=person.display_name, title=offer.title,
        issued_on=on, batch=batch, issued_by=_user(by),
    )  # fmt: skip
    context = {
        "document": document,
        "kind": kind,
        "data": offer.data,
        "person": person,
        "association_name": association_name(),
        "check_url": check_url(base_url=base_url),
        "check_link": check_url(document.check_code, base_url),
    }
    pdf = render_pdf(kind.template, context)
    with transaction.atomic():
        document.file.save("document.pdf", ContentFile(pdf), save=False)
        document.save()
    log.info("document issued", extra={"fields": {"document": document.pk, "kind": kind.key}})
    return document


def withdraw(document: Document, reason: str, *, by: Any = None) -> None:
    if document.withdrawn_at is not None:
        return
    document.withdrawn_at = timezone.now()
    document.withdrawn_by = _user(by)
    document.withdrawn_reason = reason[:300]
    document.save(update_fields=["withdrawn_at", "withdrawn_by", "withdrawn_reason"])
    log.info("document withdrawn", extra={"fields": {"document": document.pk}})


def batch_people(batch: DocumentBatch) -> Any:
    """The people a batch is for: active members of its types with this association, within the requester's
    record scope."""
    association = this_association()
    memberships = Membership.objects.filter(
        type__in=batch.membership_types.all(), status=Status.ACTIVE, person__isnull=False
    )
    memberships = memberships.filter(association=association) if association else memberships.none()
    people = Person.objects.filter(pk__in=memberships.values("person"))
    # The batch covers only the people its requester may see (D-0106); without a requester, nobody.
    people = scoped(staff(batch.created_by), "people", people) if batch.created_by is not None else people.none()
    return people.order_by("family_name", "given_name", "pk")


def run_batch(batch: DocumentBatch, on: datetime.date | None = None) -> None:
    from pypdf import PdfWriter

    on = on or association_today()
    kind = registry.get_kind(batch.kind)
    DocumentBatch.objects.filter(pk=batch.pk).update(state=BatchState.RUNNING)
    issued = skipped = 0
    writer = PdfWriter()
    try:
        for person in batch_people(batch).iterator(chunk_size=200):
            offers = [o for o in kind.offers(person, on) if o.current] if kind else []
            if not offers:
                skipped += 1
                continue
            for offer in offers:
                document = issue(batch.kind, person, offer.key, by=batch.created_by, batch=batch, on=on)
                with document.file.open("rb") as f:
                    writer.append(io.BytesIO(f.read()))
                issued += 1
        out = io.BytesIO()
        writer.write(out)
        if issued:
            batch.file.save("batch.pdf", ContentFile(out.getvalue()), save=False)
        batch.state = BatchState.DONE
    except Exception:
        batch.state = BatchState.FAILED
        log.exception("document batch failed", extra={"fields": {"batch": batch.pk}})
        raise
    finally:
        batch.issued, batch.skipped, batch.finished_at = issued, skipped, timezone.now()
        batch.save(update_fields=["state", "issued", "skipped", "file", "finished_at"])
    log.info("document batch done", extra={"fields": {"batch": batch.pk, "issued": issued, "skipped": skipped}})


def pdf_response(file: Any, filename: str, *, inline: bool = False) -> FileResponse:
    response = FileResponse(
        file.open("rb"), as_attachment=not inline, filename=filename, content_type="application/pdf"
    )
    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "private, no-store"
    return response


def file_name(document: Document) -> str:
    return f"{document.kind}-{document.issued_on.isoformat()}-{document.check_code}.pdf"


@receiver(post_delete, sender=Document, dispatch_uid="open_ams.documents.document_file")
@receiver(post_delete, sender=DocumentBatch, dispatch_uid="open_ams.documents.batch_file")
def _remove_file(sender: Any, instance: Any, **kwargs: Any) -> None:
    if instance.file:
        name, storage = instance.file.name, instance.file.storage
        transaction.on_commit(lambda: storage.delete(name))
