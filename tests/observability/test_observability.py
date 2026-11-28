# SPDX-License-Identifier: AGPL-3.0-or-later
"""Monitoring (#27, D-0099, D-0144): health and readiness, metrics behind a token, request IDs and JSON access lines,
log lines and error reports without personal data."""

import json
import logging
import sys

import pytest
import sentry_sdk
from django.db import DatabaseError, connection
from django.db.migrations.executor import MigrationExecutor
from django.http import HttpResponse
from django.urls import resolve, reverse
from django.utils.log import log_response

from open_ams import jobs
from open_ams.accounts.models import User
from open_ams.notifications.models import Message
from open_ams.observability import context, errors, health
from open_ams.observability.logs import JsonFormatter, RequestContext
from tests.test_scaffold import load_settings

pytestmark = pytest.mark.django_db

SECRET = "pat.member@example.org"  # stands for personal data that must not get out


@jobs.task(queue="test-observability")
def noop(person_id: int) -> None:
    pass


@pytest.fixture
def log_lines():
    """The JSON lines written while the test runs, through the same filter and formatter as the real handler."""
    lines: list[str] = []

    class Collect(logging.Handler):
        def emit(self, record):
            lines.append(self.format(record))

    handler = Collect()
    handler.addFilter(RequestContext())
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.addHandler(handler)
    yield lambda: [json.loads(line) for line in lines]
    root.removeHandler(handler)


# --- health and readiness ---


def test_healthz_answers_any_host_over_plain_http(client, settings):
    settings.SECURE_SSL_REDIRECT = True  # a probe calls the pod's own address over HTTP: no redirect, no host check
    response = client.get("/healthz", HTTP_HOST="10.1.2.3:8000")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert "X-Request-ID" not in response  # probes are not logged or counted


def test_readyz_checks_the_database(client, monkeypatch):
    assert client.get("/readyz", HTTP_HOST="10.1.2.3").json() == {"status": "ok"}

    def broken(*args, **kwargs):
        raise DatabaseError(f"connection to {SECRET} failed")

    monkeypatch.setattr(health.connection, "cursor", broken)
    response = client.get("/readyz", HTTP_HOST="10.1.2.3")
    assert response.status_code == 503
    assert response.json() == {"status": "unavailable", "failing": "database"}
    assert SECRET not in response.text


def test_readyz_waits_for_migrations(client, monkeypatch):
    monkeypatch.setattr(health, "_migrations_applied", False)
    monkeypatch.setattr(MigrationExecutor, "migration_plan", lambda self, targets: [("app", False)])
    response = client.get("/readyz", HTTP_HOST="10.1.2.3")
    assert response.status_code == 503
    assert response.json()["failing"] == "migrations"


def test_readyz_checks_migrations_until_they_are_all_applied(client, monkeypatch):
    monkeypatch.setattr(health, "_migrations_applied", False)
    assert client.get("/readyz").status_code == 200
    assert health._migrations_applied
    # From then on only the database is checked.
    monkeypatch.setattr(MigrationExecutor, "migration_plan", lambda self, targets: [("app", False)])
    assert client.get("/readyz").status_code == 200


# --- metrics ---


def test_metrics_are_off_without_a_token(client, settings):
    settings.METRICS_TOKEN = ""
    assert client.get("/metrics").status_code == 404


def test_metrics_need_the_token(client, settings):
    settings.METRICS_TOKEN = "scrape-token-123"
    assert client.get("/metrics").status_code == 401
    assert client.get("/metrics", HTTP_AUTHORIZATION="Bearer wrong").status_code == 401
    response = client.get("/metrics", HTTP_AUTHORIZATION="Bearer scrape-token-123", HTTP_HOST="10.1.2.3")
    assert response.status_code == 200
    assert response["Content-Type"].startswith("text/plain")


def scrape(client, settings) -> str:
    settings.METRICS_TOKEN = "scrape-token-123"
    return client.get("/metrics", HTTP_AUTHORIZATION="Bearer scrape-token-123").text


def metric_names_and_labels(text: str) -> str:
    """The metric lines without their sample values: an ID that leaked would be in a name or a label, while a value
    (a start time such as 1.7958979939876544e+09) can hold any digits by chance."""
    return "\n".join(line.rsplit(" ", 1)[0] for line in text.splitlines() if line and not line.startswith("#"))


def log_strings(lines: list[dict]) -> str:
    """Every string in the log lines, keys included; numbers (durations, IDs of the user) are left out because they
    can hold any digits by chance."""

    def walk(value):
        if isinstance(value, str):
            yield value
        elif isinstance(value, dict):
            for key, item in value.items():
                yield key
                yield from walk(item)
        elif isinstance(value, list | tuple):
            for item in value:
                yield from walk(item)

    return "\n".join(walk(lines))


def test_leak_checks_skip_numbers_but_catch_names_labels_and_strings():
    # CI failed once when a process start time, 1.7958979939876544e+09, held the request's ID by chance.
    text = 'process_start_time_seconds 1.7958979939876544e+09\nhits{route="static"} 9876540.0\n'
    assert "987654" not in metric_names_and_labels(text)
    assert "987654" in metric_names_and_labels('hits{route="portal/profile/email/987654/"} 1.0\n')
    assert "987654" not in log_strings([{"duration_ms": 12.3987654, "user_id": 987654}])
    assert "987654" in log_strings([{"message": "Not Found: /portal/profile/email/987654/"}])
    assert "987654" in log_strings([{"fields": {"path": ["/987654/"]}}])


def test_request_metrics_carry_routes_not_paths(client, settings):
    user = User.objects.create_user("member@example.org", password="a long passphrase here")
    client.force_login(user)
    client.get(reverse("portal:edit_contact", args=["email", 987654]))
    text = scrape(client, settings)
    assert 'route="portal/profile/<slug:kind_key>/<int:pk>/"' in text
    assert "987654" not in metric_names_and_labels(text)
    assert "open_ams_http_request_duration_seconds_bucket" in text


def test_metrics_show_jobs_and_messages(client, settings):
    noop.defer(person_id=1)
    job_id = noop.defer(person_id=2)
    with connection.cursor() as cursor:
        cursor.execute("UPDATE procrastinate_jobs SET status = 'doing' WHERE id = %s", [job_id])
        cursor.execute("UPDATE procrastinate_jobs SET status = 'failed' WHERE id = %s", [job_id])
    Message.objects.create(
        kind="test", topic="test", to_address=SECRET, template_key="test", backend="direct", status="failed"
    )
    text = scrape(client, settings)
    assert 'open_ams_jobs{queue="test-observability",status="todo"} 1.0' in text
    assert 'open_ams_jobs{queue="test-observability",status="failed"} 1.0' in text
    assert "open_ams_jobs_stuck 0.0" in text
    assert 'open_ams_messages{status="failed"} 1.0' in text
    assert 'open_ams_messages{status="queued"} 0.0' in text
    assert SECRET not in text


# --- request IDs and access lines ---


def test_every_request_gets_an_id(client):
    first = client.get(reverse("account_login"))["X-Request-ID"]
    second = client.get(reverse("account_login"))["X-Request-ID"]
    assert len(first) == 32
    assert first != second


def test_a_proxy_request_id_is_kept_when_it_looks_like_one(client):
    assert client.get(reverse("account_login"), HTTP_X_REQUEST_ID="abc-123-def")["X-Request-ID"] == "abc-123-def"
    unsafe = 'x"\n{"level": "forged"}'
    assert client.get(reverse("account_login"), HTTP_X_REQUEST_ID=unsafe)["X-Request-ID"] != unsafe


def test_the_access_line_has_route_user_and_request_id_but_no_path(client, log_lines):
    user = User.objects.create_user(SECRET, password="a long passphrase here")
    client.force_login(user)
    response = client.get(reverse("portal:edit_contact", args=["email", 987654]) + "?q=" + SECRET)
    lines = [line for line in log_lines() if line["logger"] == "open_ams.requests"]
    assert len(lines) == 1
    line = lines[0]
    assert line["route"] == "portal/profile/<slug:kind_key>/<int:pk>/"
    assert line["user_id"] == user.pk
    assert line["request_id"] == response["X-Request-ID"]
    assert line["method"] == "GET"
    assert line["status"] == response.status_code
    assert isinstance(line["duration_ms"], float)
    everything = json.dumps(log_lines())
    assert "987654" not in log_strings(log_lines())
    assert SECRET not in everything


def test_static_files_are_counted_under_one_route_and_not_logged(client, settings, log_lines):
    client.get("/static/no-such-file-987654.css")
    assert not [line for line in log_lines() if line["logger"] == "open_ams.requests"]
    text = scrape(client, settings)
    assert 'route="static"' in text
    assert "987654" not in metric_names_and_labels(text)


def test_django_lines_lose_the_path(client, rf, log_lines):
    request = rf.get(path := reverse("portal:edit_contact", args=["email", 987654]))
    request.resolver_match = resolve(path)
    log_response("Not Found: %s", request.path, response=HttpResponse(status=404), request=request)
    assert client.get("/no-such-page/secret-reset-key/").status_code == 404
    not_found = [line["message"] for line in log_lines() if line["logger"] == "django.request"]
    assert not_found == ["Not Found: portal/profile/<slug:kind_key>/<int:pk>/", "Not Found: -"]
    everything = json.dumps(log_lines())
    assert "987654" not in log_strings(log_lines())
    assert "secret-reset-key" not in everything


def test_exceptions_are_logged_by_type_and_frames_only(log_lines):
    try:
        raise ValueError(f"duplicate key (email)=({SECRET})")
    except ValueError:
        logging.getLogger("open_ams.test").exception("saving failed")
    (line,) = [line for line in log_lines() if line["logger"] == "open_ams.test"]
    assert line["message"] == "saving failed"
    assert line["level"] == "ERROR"
    assert line["exception"]["type"] == "ValueError"
    assert line["exception"]["frames"][-1]["function"] == "test_exceptions_are_logged_by_type_and_frames_only"
    assert SECRET not in json.dumps(line)


def test_job_arguments_are_cut_from_procrastinate_lines(log_lines):
    job = {"id": 7, "task_name": "people.notify", "call_string": f"people.notify[7](email={SECRET!r})"}
    logging.getLogger("procrastinate.worker").info(
        f"Job {job['call_string']} succeeded", extra={"job": job, "action": "job_success"}
    )
    (line,) = [line for line in log_lines() if line["logger"] == "procrastinate.worker"]
    assert line["message"] == "Job people.notify[7] succeeded"
    assert SECRET not in json.dumps(line)


def test_only_listed_extra_fields_are_written(log_lines):
    logging.getLogger("open_ams.test").info("done", extra={"fields": {"count": 3}, "person": {"email": SECRET}})
    (line,) = [line for line in log_lines() if line["logger"] == "open_ams.test"]
    assert line["count"] == 3
    assert SECRET not in json.dumps(line)


def test_bad_log_settings_are_refused():
    base = {"DATABASE_URL": "postgres://x@localhost/x", "SECRET_KEY": "x"}
    assert "OPEN_AMS_LOG_FORMAT" in load_settings({**base, "OPEN_AMS_LOG_FORMAT": "xml"}).stderr
    assert "OPEN_AMS_LOG_LEVEL" in load_settings({**base, "OPEN_AMS_LOG_LEVEL": "loud"}).stderr


def test_command_output_stays_clean_of_log_lines():
    import subprocess

    result = subprocess.run(
        [sys.executable, "manage.py", "shell", "--no-imports", "-c",
         "import logging; logging.getLogger('open_ams.test').warning('to stderr'); print('result')"],
        capture_output=True, text=True, check=True,
    )  # fmt: skip
    assert result.stdout.strip() == "result"
    assert json.loads(result.stderr.strip().splitlines()[-1])["message"] == "to stderr"


# --- error reports ---


def fat_event() -> dict:
    return {
        "event_id": "a" * 32,
        "level": "error",
        "logger": "django.request",
        "platform": "python",
        "exception": {
            "values": [
                {
                    "type": "IntegrityError",
                    "module": "django.db.utils",
                    "value": f"Key (email)=({SECRET}) already exists",
                    "mechanism": {"type": "django", "handled": False, "data": {"x": SECRET}},
                    "stacktrace": {
                        "frames": [
                            {"filename": "open_ams/people/service.py", "function": "save", "lineno": 12,
                             "context_line": "person.save()", "vars": {"email": SECRET}},
                        ]
                    },
                }
            ]
        },
        "logentry": {"message": "Saving %s failed", "params": [SECRET], "formatted": f"Saving {SECRET} failed"},
        "message": f"Saving {SECRET} failed",
        "request": {
            "method": "POST",
            "url": f"https://ams.example.org/portal/?email={SECRET}",
            "query_string": f"email={SECRET}",
            "data": {"email": SECRET},
            "cookies": {"sessionid": "abc"},
            "headers": {"Cookie": "sessionid=abc"},
        },
        "user": {"id": "5", "email": SECRET, "ip_address": "203.0.113.9"},
        "breadcrumbs": {"values": [{"message": f"SELECT ... {SECRET}"}]},
        "extra": {"person": SECRET},
        "contexts": {"runtime": {"name": "CPython", "version": "3.14.0"}, "person": {"email": SECRET}},
    }  # fmt: skip


def test_scrub_keeps_types_frames_and_ids_only():
    clean = errors.scrub(fat_event())
    assert SECRET not in json.dumps(clean)
    assert "203.0.113.9" not in json.dumps(clean)
    assert "sessionid" not in json.dumps(clean)
    value = clean["exception"]["values"][0]
    assert value["type"] == "IntegrityError"
    assert "value" not in value
    assert value["stacktrace"]["frames"][0] == {
        "filename": "open_ams/people/service.py",
        "function": "save",
        "lineno": 12,
        "context_line": "person.save()",
    }
    assert clean["logentry"] == {"message": "Saving %s failed"}
    assert clean["request"] == {"method": "POST"}
    assert clean["contexts"] == {"runtime": {"name": "CPython", "version": "3.14.0"}}
    assert "user" not in clean  # outside a request there is no user


def test_scrub_adds_the_request_id_route_and_user_id(rf):
    user = User.objects.create_user(SECRET, password="a long passphrase here")
    request = rf.get("/portal/")
    request.user = user
    token = context.current.set(context.RequestInfo("req-12345678", request, route="portal/"))
    try:
        clean = errors.scrub(fat_event())
    finally:
        context.current.reset(token)
    assert clean["user"] == {"id": str(user.pk)}
    assert clean["tags"] == {"request_id": "req-12345678", "route": "portal/"}


def test_a_reported_error_leaves_without_personal_data(monkeypatch):
    monkeypatch.setenv("SENTRY_AGENT_HINTS", "0")
    sent = []

    class Capture(sentry_sdk.transport.Transport):
        def capture_envelope(self, envelope):
            sent.append(envelope.serialize().decode())

    errors.init("https://public@errors.example.org/1", "test", transport=Capture)
    try:
        try:
            raise ValueError(f"no person with email {SECRET}")
        except ValueError:
            sentry_sdk.capture_exception()
        sentry_sdk.get_client().flush()
    finally:
        sentry_sdk.init()  # off again
    assert sent
    assert "ValueError" in sent[0]
    assert SECRET not in "".join(sent)
