# SPDX-License-Identifier: AGPL-3.0-or-later
"""The optional Sentry-compatible error service (Sentry, GlitchTip; D-0099, D-0144), on when ``OPEN_AMS_SENTRY_DSN``
is set.

Error reports leave the server, so ``scrub`` rebuilds each event from an allow-list rather than removing what looks
personal: the exception types and stack frames (file, line, function and source lines, no local variables), the
level and logger, the log message's template without its values, the request method, the route, the request ID and
the user ID, the release and environment, and the runtime. Exception messages, request URLs, headers, cookies,
bodies, query strings, breadcrumbs (log lines, SQL) and extra data are all dropped. No performance tracing.
"""

from importlib.metadata import PackageNotFoundError, version

from open_ams.observability.context import current, user_id

_FRAME_KEYS = ("filename", "abs_path", "module", "function", "lineno", "colno", "in_app", "pre_context",
               "context_line", "post_context")  # fmt: skip
_TOP_KEYS = ("event_id", "timestamp", "platform", "level", "logger", "release", "environment", "server_name", "sdk",
             "fingerprint", "transaction_info")  # fmt: skip


def scrub(event: dict, hint: dict | None = None) -> dict:
    clean = {key: event[key] for key in _TOP_KEYS if key in event}
    exceptions = []
    for value in (event.get("exception") or {}).get("values") or []:
        item = {key: value[key] for key in ("type", "module") if key in value}
        if mechanism := value.get("mechanism"):
            item["mechanism"] = {key: mechanism[key] for key in ("type", "handled") if key in mechanism}
        frames = ((value.get("stacktrace") or {}).get("frames")) or []
        item["stacktrace"] = {"frames": [{key: frame[key] for key in _FRAME_KEYS if key in frame} for frame in frames]}
        exceptions.append(item)
    if exceptions:
        clean["exception"] = {"values": exceptions}
    logentry = event.get("logentry") or {}
    if template := logentry.get("message"):
        clean["logentry"] = {"message": template}  # the template only: its params can hold anything
    runtime = (event.get("contexts") or {}).get("runtime")
    if runtime:
        clean["contexts"] = {"runtime": runtime}
    tags = {}
    if method := (event.get("request") or {}).get("method"):
        clean["request"] = {"method": method}
    info = current.get()
    if info is not None:
        tags["request_id"] = info.request_id
        match = getattr(info.request, "resolver_match", None)
        if route := info.route or (match.route if match else None):
            tags["route"] = route
        if (uid := user_id(info.request)) is not None:
            clean["user"] = {"id": str(uid)}
    if tags:
        clean["tags"] = tags
    return clean


def init(dsn: str, environment: str | None, transport=None) -> None:
    """Turn error reports on. ``transport`` is for tests."""
    import sentry_sdk
    from sentry_sdk.integrations.django import DjangoIntegration

    try:
        release = f"open-ams@{version('open-ams')}"
    except PackageNotFoundError:
        release = None
    sentry_sdk.init(
        dsn=dsn,
        environment=environment,
        release=release,
        integrations=[DjangoIntegration()],
        before_send=scrub,
        before_breadcrumb=lambda crumb, hint: None,
        max_breadcrumbs=0,
        max_request_body_size="never",
        traces_sample_rate=None,
        data_collection={"user_info": False, "stack_frame_variables": False},
        transport=transport,
    )
