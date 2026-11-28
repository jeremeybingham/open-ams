# SPDX-License-Identifier: AGPL-3.0-or-later
"""Queue sources for background jobs (D-0019): jobs that failed after their last retry, and stuck ones. They are
resolved outside the staff screens (the worker's log, a restart), so they have no link and are cleared with "done"."""

import datetime

from django.utils.translation import gettext_lazy as _

from open_ams.attention.core import Item, QueueSource, register_source
from open_ams.jobs import JobRecord, failed_jobs, stuck_jobs
from open_ams.permissions import Subject

PERMISSION = "attention.view_job_problems"
_EPOCH = datetime.datetime(2000, 1, 1, tzinfo=datetime.UTC)


def _item(job: JobRecord) -> Item:
    return Item(
        key=str(job.id),
        title=job.task_name,
        since=job.last_event_at or _EPOCH,
        detail=_("Queue %(queue)s, %(attempts)s attempts") % {"queue": job.queue, "attempts": job.attempts},
    )


def _failed(subject: Subject):
    jobs = sorted(failed_jobs(limit=10_000), key=lambda j: j.last_event_at or _EPOCH)
    return (_item(j) for j in jobs)


def _stuck(subject: Subject):
    return (_item(j) for j in stuck_jobs(limit=10_000))


register_source(
    QueueSource("failed_jobs", _("Failed background jobs"), PERMISSION, _failed, order=900),
    QueueSource("stuck_jobs", _("Stuck background jobs"), PERMISSION, _stuck, order=910),
)
