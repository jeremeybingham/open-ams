# SPDX-License-Identifier: AGPL-3.0-or-later
"""The task and schedule decorators: a thin layer over Procrastinate's Django app."""

import datetime
import functools
from collections.abc import Callable
from typing import Any

from django.conf import settings
from procrastinate.contrib.django import app

DEFAULT_QUEUE = "default"


class Task:
    """A function that can be queued as a job. Calling it runs it inline."""

    def __init__(self, job: Any) -> None:
        self._job = job
        functools.update_wrapper(self, job.func)

    @property
    def name(self) -> str:
        return self._job.name

    def __call__(self, *args: Any, **kwargs: Any) -> Any:
        return self._job(*args, **kwargs)

    def defer(self, **kwargs: Any) -> int:
        """Queue the job now; returns the job id."""
        return self._job.defer(**kwargs)

    def defer_at(self, when: datetime.datetime, **kwargs: Any) -> int:
        """Queue the job to run at ``when`` (an aware datetime); returns the job id."""
        if when.tzinfo is None:
            raise ValueError("defer_at needs an aware datetime (D-0021)")
        return self._job.configure(schedule_at=when).defer(**kwargs)


def task(
    func: Callable | None = None,
    *,
    name: str | None = None,
    queue: str = DEFAULT_QUEUE,
    retry: int = 0,
    lock: str | None = None,
) -> Any:
    """Make ``func`` a job. ``retry`` is how many times a failure is retried; jobs sharing a ``lock`` run one at a time.

    Use as ``@task`` or ``@task(queue=..., retry=...)``.
    """

    def decorate(f: Callable) -> Task:
        return Task(app.task(f, name=name or _default_name(f), queue=queue, retry=retry, lock=lock))

    return decorate(func) if func is not None else decorate


def schedule(cron: str, *, name: str | None = None, queue: str = DEFAULT_QUEUE) -> Callable[[Callable], Task]:
    """Run a function that takes no arguments on a cron schedule (five fields) in ``ASSOCIATION_TIME_ZONE``.

    If the worker was down at the scheduled time, the run is skipped, not caught up.
    """

    def decorate(f: Callable) -> Task:
        @functools.wraps(f)
        def run(timestamp: int) -> Any:  # Procrastinate passes the scheduled time; our schedules do not use it
            return f()

        job = app.task(run, name=name or _default_name(f), queue=queue, lock=name or _default_name(f))
        app.periodic(cron=cron, tzinfo=settings.ASSOCIATION_TIME_ZONE)(job)
        return Task(job)

    return decorate


def _default_name(f: Callable) -> str:
    return f"{f.__module__}.{f.__qualname__}"
