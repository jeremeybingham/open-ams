# SPDX-License-Identifier: AGPL-3.0-or-later
"""Log lines as JSON objects on standard error (command output keeps standard output) (D-0099, D-0144).

Each line has ``time`` (UTC, ISO 8601), ``level``, ``logger``, ``message``, and, during a request, ``request_id``,
``user_id`` and ``route``. Our own lines add fields with ``extra={"fields": {...}}``; nothing else from ``extra`` is
written, since libraries put whole requests and jobs there.

What could carry personal data is cut down:

- an exception is written as its type and its frames (file, line, function), never its message, which can quote
  values (a unique-constraint error quotes the email address);
- a request path in a Django line ("Not Found: /accounts/password/reset/key/...") is replaced by the route;
- a Procrastinate line's job call (``task[7](person_id=3)``) loses its arguments.

Our own messages must hold no personal data in the first place: IDs and counts, not names or addresses.
"""

import datetime
import json
import logging
import traceback

from open_ams.observability.context import current, user_id


class RequestContext(logging.Filter):
    """Adds ``request_id``, ``user_id`` and ``route`` to each record (None outside a request)."""

    def filter(self, record: logging.LogRecord) -> bool:
        info = current.get()
        record.request_id = info.request_id if info else None
        record.route = info.route if info else None
        record.user_id = user_id(info.request) if info else None
        return True


def clean_message(record: logging.LogRecord) -> str:
    message = record.getMessage()
    request = getattr(record, "request", None)
    path = getattr(request, "path", None)
    if path and path != "/" and path in message:
        match = getattr(request, "resolver_match", None)
        message = message.replace(path, match.route if match else "-")
    job = getattr(record, "job", None)
    if isinstance(job, dict) and job.get("call_string"):
        message = message.replace(job["call_string"], f"{job.get('task_name')}[{job.get('id')}]")
    return message


def exception_summary(exc_info) -> dict:
    """The exception type, its causes' types and the frames, without any message text."""
    _, exc, tb = exc_info
    frames = [
        {"file": frame.filename, "line": frame.lineno, "function": frame.name} for frame in traceback.extract_tb(tb)
    ]
    causes = []
    inner = exc.__cause__ or exc.__context__ if exc else None
    while inner is not None and len(causes) < 5:
        causes.append(_type_name(inner))
        inner = inner.__cause__ or inner.__context__
    summary = {"type": _type_name(exc), "frames": frames}
    if causes:
        summary["causes"] = causes
    return summary


def _type_name(exc: BaseException | None) -> str:
    if exc is None:
        return "None"
    kind = type(exc)
    return kind.__qualname__ if kind.__module__ == "builtins" else f"{kind.__module__}.{kind.__qualname__}"


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        line = {
            "time": datetime.datetime.fromtimestamp(record.created, datetime.UTC).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "message": clean_message(record),
        }
        for key in ("request_id", "user_id", "route"):
            if getattr(record, key, None) is not None:
                line[key] = getattr(record, key)
        if isinstance(status := getattr(record, "status_code", None), int):
            line["status"] = status
        fields = getattr(record, "fields", None)
        if isinstance(fields, dict):
            line.update({key: value for key, value in fields.items() if key not in line and value is not None})
        if record.exc_info and record.exc_info[0] is not None:
            line["exception"] = exception_summary(record.exc_info)
        return json.dumps(line, default=str)


class TextFormatter(logging.Formatter):
    """One readable line for a developer's terminal (the default when DEBUG is on). It keeps full tracebacks, with
    their messages: DEBUG already shows them on error pages, and it is never on where real members are."""

    def format(self, record: logging.LogRecord) -> str:
        time = datetime.datetime.fromtimestamp(record.created, datetime.UTC).strftime("%H:%M:%S")
        line = f"{time} {record.levelname:<7} {record.name}: {clean_message(record)}"
        fields = getattr(record, "fields", None)
        if isinstance(fields, dict) and fields:
            line += " " + " ".join(f"{key}={value}" for key, value in fields.items())
        if getattr(record, "request_id", None):
            line += f" [{record.request_id}]"
        if record.exc_info and record.exc_info[0] is not None:
            line += "\n" + self.formatException(record.exc_info)
        return line
