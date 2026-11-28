# SPDX-License-Identifier: AGPL-3.0-or-later
"""The documents module's background job (D-0019, D-0169): a staff batch."""

from open_ams.documents import service
from open_ams.documents.models import BatchState, DocumentBatch
from open_ams.jobs import task


@task(name="open_ams.documents.run_batch")
def run_batch(batch_id: int) -> None:
    batch = DocumentBatch.objects.filter(pk=batch_id, state=BatchState.QUEUED).first()
    if batch is not None:
        service.run_batch(batch)
