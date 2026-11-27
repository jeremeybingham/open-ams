# SPDX-License-Identifier: AGPL-3.0-or-later
"""open_ams.jobs: queue and run jobs, schedules, failed and stuck jobs, nightly pruning (D-0019, D-0108)."""

import datetime
import logging
import zoneinfo

import pytest
from django.core.management import call_command
from django.db import connection

from open_ams import jobs
from open_ams.jobs import retention
from tests.test_scaffold import load_settings

ran: list[int] = []


@jobs.task(queue="test-jobs")
def record(number: int) -> None:
    ran.append(number)


@jobs.task(name="tests.jobs.always_fails", queue="test-jobs")
def always_fails() -> None:
    raise ValueError("boom")


def sql(query: str, params: list | None = None) -> list[tuple]:
    with connection.cursor() as cursor:
        cursor.execute(query, params or [])
        return cursor.fetchall() if cursor.description else []


def make_job(status: str, age: datetime.timedelta = datetime.timedelta(0)) -> int:
    """A job in ``status`` whose events all happened ``age`` ago."""
    job_id = record.defer(number=0)
    if status != "todo":
        sql("UPDATE procrastinate_jobs SET status = 'doing' WHERE id = %s", [job_id])
    if status not in {"todo", "doing"}:
        sql("UPDATE procrastinate_jobs SET status = %s WHERE id = %s", [status, job_id])
    sql("UPDATE procrastinate_events SET at = NOW() - %s WHERE job_id = %s", [age, job_id])
    return job_id


def job_ids() -> set[int]:
    return {row[0] for row in sql("SELECT id FROM procrastinate_jobs")}


def test_a_task_still_runs_inline():
    ran.clear()
    record(5)
    assert ran == [5]


@pytest.mark.django_db(transaction=True)
def test_the_worker_runs_a_queued_job():
    ran.clear()
    job_id = record.defer(number=7)
    call_command("worker", "--one-shot", "--queues", "test-jobs")
    assert ran == [7]
    assert sql("SELECT status::text FROM procrastinate_jobs WHERE id = %s", [job_id]) == [("succeeded",)]


@pytest.mark.django_db(transaction=True)
def test_a_failed_job_is_listed_without_its_arguments():
    job_id = always_fails.defer()
    call_command("worker", "--one-shot", "--queues", "test-jobs")
    failed = jobs.failed_jobs()
    assert [(job.id, job.task_name, job.status) for job in failed] == [(job_id, "tests.jobs.always_fails", "failed")]
    assert not hasattr(failed[0], "args")


@pytest.mark.django_db
def test_defer_at_queues_for_later_and_needs_an_aware_time():
    when = datetime.datetime(2030, 1, 1, 9, tzinfo=datetime.UTC)
    job_id = record.defer_at(when, number=1)
    assert sql("SELECT scheduled_at FROM procrastinate_jobs WHERE id = %s", [job_id]) == [(when,)]
    with pytest.raises(ValueError, match="aware"):
        record.defer_at(datetime.datetime(2030, 1, 1, 9), number=1)


def test_the_nightly_prune_is_scheduled_in_the_association_time_zone(settings):
    from procrastinate.contrib.django import app  # tests may look at the queue directly

    periodic = app.periodic_registry.periodic_tasks[("open_ams.jobs.prune", "")]
    assert periodic.cron == "30 2 * * *"
    assert periodic.tzinfo == zoneinfo.ZoneInfo(settings.ASSOCIATION_TIME_ZONE)


@pytest.mark.django_db
def test_stuck_jobs_are_running_without_a_worker_or_waiting_too_long():
    running_orphan = make_job("doing")
    waiting_long = make_job("todo", age=datetime.timedelta(hours=2))
    make_job("todo")  # just queued
    make_job("todo", age=datetime.timedelta(minutes=10))  # waiting, but not long
    future = record.defer_at(datetime.datetime.now(datetime.UTC) + datetime.timedelta(days=1), number=0)
    sql("UPDATE procrastinate_events SET at = NOW() - interval '1 day' WHERE job_id = %s", [future])

    assert {job.id for job in jobs.stuck_jobs()} == {running_orphan, waiting_long}


@pytest.mark.django_db
def test_pruning_keeps_finished_jobs_30_days_and_failed_jobs_a_year():
    day = datetime.timedelta(days=1)
    keep = {
        make_job("succeeded", 29 * day),
        make_job("failed", 364 * day),
        make_job("todo", 400 * day),
        make_job("doing", 400 * day),
    }
    gone = {
        make_job("succeeded", 31 * day),
        make_job("cancelled", 31 * day),
        make_job("failed", 366 * day),
    }

    counts = jobs.run_pruners()

    assert (counts["finished jobs"], counts["failed jobs"]) == (2, 1)
    assert keep <= job_ids()
    assert not gone & job_ids()


@pytest.mark.django_db
def test_pruning_follows_the_retention_settings(settings):
    settings.RETENTION_FINISHED_JOBS_DAYS = 5
    old = make_job("succeeded", datetime.timedelta(days=6))
    jobs.run_pruners()
    assert old not in job_ids()


@pytest.mark.django_db
def test_one_failing_pruner_does_not_stop_the_others(monkeypatch, caplog):
    ran_after: list[str] = []

    def broken() -> int:
        raise RuntimeError("row value: Jane Example")

    def later() -> int:
        ran_after.append("later")
        return 3

    monkeypatch.setattr(retention, "_pruners", {"broken": broken, "later": later})
    with caplog.at_level(logging.INFO, logger="open_ams.jobs.retention"), pytest.raises(RuntimeError, match="broken"):
        jobs.run_pruners()
    assert ran_after == ["later"]
    assert "pruned later: 3" in caplog.text
    assert "pruning broken failed: RuntimeError" in caplog.text
    assert "Jane" not in caplog.text  # no data from the error in the log (D-0099)


def test_a_pruner_name_is_registered_once(monkeypatch):
    monkeypatch.setattr(retention, "_pruners", {})
    jobs.register_pruner("x")(lambda: 0)
    with pytest.raises(ValueError, match="already registered"):
        jobs.register_pruner("x")(lambda: 1)


@pytest.mark.parametrize(
    ("env", "message"),
    [
        ({"OPEN_AMS_TIME_ZONE": "Mars/Olympus"}, "OPEN_AMS_TIME_ZONE must be an IANA time zone"),
        ({"OPEN_AMS_RETENTION_FINISHED_JOBS_DAYS": "thirty"}, "must be a whole number"),
        ({"OPEN_AMS_RETENTION_FAILED_JOBS_DAYS": "0"}, "must be at least 1"),
    ],
)
def test_bad_job_settings_are_refused(env, message):
    result = load_settings({"DEBUG": "1", "DATABASE_URL": "postgres://u:p@localhost/db", **env})
    assert result.returncode != 0
    assert message in result.stderr
