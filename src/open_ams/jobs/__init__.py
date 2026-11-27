# SPDX-License-Identifier: AGPL-3.0-or-later
"""Background jobs and schedules (D-0019).

The only place that talks to the queue. Modules use these names and never import Procrastinate, so the queue can
move to ``django.tasks`` later without touching them (import-linter checks it).

- ``@task`` turns a function into a job: ``send_receipt.defer(invoice_id=7)`` queues it, ``send_receipt(...)``
  still runs it inline. Job arguments are JSON values; pass ids, never personal data (D-0099).
- ``@schedule("0 3 * * *")`` runs a function with no arguments on a cron schedule, in the association's time zone
  (``ASSOCIATION_TIME_ZONE``, D-0021).
- ``failed_jobs()`` and ``stuck_jobs()`` list jobs that need a person, for the staff work queue (v0.2).
- ``register_pruner`` adds a step to the nightly retention job (D-0108).

Put a module's tasks in its ``tasks.py``: the worker imports every installed app's ``tasks`` module at start.
"""

from open_ams.jobs.core import Task, schedule, task
from open_ams.jobs.health import JobRecord, failed_jobs, stuck_jobs
from open_ams.jobs.retention import register_pruner, run_pruners

__all__ = [
    "JobRecord",
    "Task",
    "failed_jobs",
    "register_pruner",
    "run_pruners",
    "schedule",
    "stuck_jobs",
    "task",
]
