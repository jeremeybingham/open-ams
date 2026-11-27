# SPDX-License-Identifier: AGPL-3.0-or-later
"""Jobs that need a person: failed ones and stuck ones, for the staff work queue (v0.2) and the dashboard.

Job arguments are left out on purpose: the work queue shows the task, not its data (D-0099).
"""

import datetime
from dataclasses import dataclass

from django.db import connection

# A running job is stuck when its worker has sent no heartbeat for this long (workers beat every 10 seconds).
STALLED_WORKER_AFTER = datetime.timedelta(minutes=5)
# A waiting job is stuck when it has been due this long and no worker took it (usually: no worker is running).
WAITING_TOO_LONG = datetime.timedelta(hours=1)


@dataclass(frozen=True)
class JobRecord:
    id: int
    task_name: str
    queue: str
    status: str
    attempts: int
    last_event_at: datetime.datetime | None


_SELECT = """
SELECT job.id, job.task_name, job.queue_name, job.status::text, job.attempts,
       (SELECT max(event.at) FROM procrastinate_events event WHERE event.job_id = job.id) AS last_event_at
  FROM procrastinate_jobs job
"""


def failed_jobs(limit: int = 100) -> list[JobRecord]:
    """Jobs that failed after their last retry, newest first."""
    return _fetch(_SELECT + " WHERE job.status = 'failed' ORDER BY last_event_at DESC NULLS LAST LIMIT %s", [limit])


def stuck_jobs(limit: int = 100) -> list[JobRecord]:
    """Jobs whose worker died while running them, and due jobs no worker has taken for ``WAITING_TOO_LONG``."""
    query = (
        _SELECT
        + """
      LEFT JOIN procrastinate_workers worker ON worker.id = job.worker_id
     WHERE (job.status = 'doing'
            AND (worker.id IS NULL OR worker.last_heartbeat < NOW() - %s))
        OR (job.status = 'todo'
            AND COALESCE(job.scheduled_at,
                         (SELECT max(event.at) FROM procrastinate_events event WHERE event.job_id = job.id))
                < NOW() - %s)
     ORDER BY job.id
     LIMIT %s
    """
    )
    return _fetch(query, [STALLED_WORKER_AFTER, WAITING_TOO_LONG, limit])


def _fetch(query: str, params: list) -> list[JobRecord]:
    with connection.cursor() as cursor:
        cursor.execute(query, params)
        return [JobRecord(*row) for row in cursor.fetchall()]
