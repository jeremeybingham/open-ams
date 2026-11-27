# SPDX-License-Identifier: AGPL-3.0-or-later
"""Job queue gauges for ``/metrics`` (D-0099, D-0144): jobs waiting, running and failed by queue, and stuck jobs.

Finished jobs are left out: the count would only follow the pruning.
"""

from django.db import connection

from open_ams.jobs.health import stuck_jobs
from open_ams.observability import register_gauge


def _jobs():
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT queue_name, status::text, count(*) FROM procrastinate_jobs"
            " WHERE status IN ('todo', 'doing', 'failed') GROUP BY 1, 2"
        )
        for queue, status, count in cursor.fetchall():
            yield (queue, status), count


def _stuck():
    yield (), len(stuck_jobs(limit=10_000))


register_gauge("open_ams_jobs", "Jobs by queue and status (todo, doing, failed)", ["queue", "status"], _jobs)
register_gauge("open_ams_jobs_stuck", "Jobs whose worker died or that no worker took", [], _stuck)
