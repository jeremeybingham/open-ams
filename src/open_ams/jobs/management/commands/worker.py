# SPDX-License-Identifier: AGPL-3.0-or-later
"""``manage.py worker``: run queued jobs and the schedules until stopped (SIGTERM or Ctrl-C finishes running jobs)."""

from django.core.management.base import BaseCommand
from procrastinate.contrib.django import app


class Command(BaseCommand):
    help = "Run background jobs and schedules (the worker process)."

    def add_arguments(self, parser):
        parser.add_argument("--queues", default="", help="comma-separated queues to take jobs from (default: all)")
        parser.add_argument("--concurrency", type=int, default=1, help="jobs run at the same time (default: 1)")
        parser.add_argument("--one-shot", action="store_true", help="run the jobs that are due, then stop")

    def handle(self, *args, queues: str, concurrency: int, one_shot: bool, **options) -> None:
        # The worker needs its own connection pool, outside Django's per-request connections.
        with app.replace_connector(app.connector.get_worker_connector()):
            app.run_worker(
                queues=[queue.strip() for queue in queues.split(",") if queue.strip()] or None,
                concurrency=concurrency,
                wait=not one_shot,
            )
