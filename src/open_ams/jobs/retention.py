# SPDX-License-Identifier: AGPL-3.0-or-later
"""The nightly retention job (D-0108): each module registers a pruner; the job runs them all and logs the counts.

A pruner takes no arguments, deletes what its retention settings allow and returns how many records it deleted.
"""

import logging
from collections.abc import Callable

from django.conf import settings
from django.db import connection

logger = logging.getLogger(__name__)

_pruners: dict[str, Callable[[], int]] = {}


def register_pruner(name: str) -> Callable[[Callable[[], int]], Callable[[], int]]:
    """Add a step to the nightly pruning job. ``name`` appears in the log line with the count."""

    def decorate(func: Callable[[], int]) -> Callable[[], int]:
        if name in _pruners and _pruners[name] is not func:
            raise ValueError(f"a pruner named {name!r} is already registered")
        _pruners[name] = func
        return func

    return decorate


def run_pruners() -> dict[str, int]:
    """Run every pruner; one failing does not stop the others, but the job fails at the end so it shows up."""
    counts: dict[str, int] = {}
    failed: list[str] = []
    for name, pruner in _pruners.items():
        try:
            counts[name] = pruner()
        except Exception as error:
            failed.append(name)
            # Only the type: database errors can quote row values (D-0099).
            logger.error("pruning %s failed: %s", name, type(error).__name__)
        else:
            logger.info("pruned %s: %d", name, counts[name])
    if failed:
        raise RuntimeError(f"pruning failed for: {', '.join(failed)}")
    return counts


# Jobs whose last event is older than the cut-off. Deleting a job deletes its events (foreign key cascade).
_DELETE_JOBS = """
DELETE FROM procrastinate_jobs job
 WHERE job.status = ANY(%s::procrastinate_job_status[])
   AND EXISTS (SELECT 1 FROM procrastinate_events event WHERE event.job_id = job.id)
   AND NOT EXISTS (SELECT 1 FROM procrastinate_events event
                    WHERE event.job_id = job.id AND event.at >= NOW() - make_interval(days => %s))
"""


@register_pruner("finished jobs")
def prune_finished_jobs() -> int:
    return _delete_jobs(["succeeded", "cancelled", "aborted"], settings.RETENTION_FINISHED_JOBS_DAYS)


@register_pruner("failed jobs")
def prune_failed_jobs() -> int:
    return _delete_jobs(["failed"], settings.RETENTION_FAILED_JOBS_DAYS)


def _delete_jobs(statuses: list[str], days: int) -> int:
    with connection.cursor() as cursor:
        cursor.execute(_DELETE_JOBS, [statuses, days])
        return cursor.rowcount
