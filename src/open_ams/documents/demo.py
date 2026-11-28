# SPDX-License-Identifier: AGPL-3.0-or-later
"""Demo letters and certificates (D-0137, D-0169): letters of good standing for three members who may have one, a
membership certificate for one of them, one letter withdrawn, and a finished batch holding the three letters with
their combined PDF. The PDFs are real files under MEDIA_ROOT, so the staff and check pages can be tried at once;
the numbers stay small because each PDF takes a moment to make.

Reads ``members`` from the people step and ``association`` from the memberships step.
"""

import io

from django.core.files.base import ContentFile
from django.test import override_settings
from django.utils import timezone

from open_ams.demo import Demo, register
from open_ams.documents import registry, service
from open_ams.documents.models import BatchState, Document, DocumentBatch
from open_ams.memberships.models import MembershipType


@register("documents", fills=["documents.Document", "documents.DocumentBatch"])
def build(demo: Demo) -> None:
    # The install's association setting is not set yet while the demo is built: the documents read this one.
    with override_settings(ASSOCIATION_UUID=demo.made["association"].uuid):
        _build(demo)


def _build(demo: Demo) -> None:
    from pypdf import PdfWriter

    user = demo.staff.user
    batch = DocumentBatch.objects.create(
        kind="good_standing", title="Letters for the spring awards", created_by=user, state=BatchState.RUNNING
    )
    batch.membership_types.set(MembershipType.objects.filter(code="member"))
    letters: list[Document] = []
    for person in demo.made["members"]:
        if len(letters) == 3:
            break
        if registry.in_good_standing(person, demo.today):
            letters.append(service.issue("good_standing", person, by=user, batch=batch, on=demo.today))
    writer = PdfWriter()
    for letter in letters:
        with letter.file.open("rb") as f:
            writer.append(io.BytesIO(f.read()))
    out = io.BytesIO()
    writer.write(out)
    if letters:
        batch.file.save("batch.pdf", ContentFile(out.getvalue()), save=False)
    batch.state, batch.issued, batch.finished_at = BatchState.DONE, len(letters), timezone.now()
    batch.save()
    certificates = 0
    if letters:
        offers = registry.get_kind("membership_certificate").offers(letters[0].person, demo.today)
        if offers:
            service.issue("membership_certificate", letters[0].person, offers[0].key, by=user, on=demo.today)
            certificates = 1
    if len(letters) > 1:
        service.withdraw(letters[-1], "Issued with the wrong date", by=user)
    demo.count("letters of good standing", len(letters))
    demo.count("membership certificates", certificates)
    demo.count("document batches", 1)
