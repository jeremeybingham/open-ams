# SPDX-License-Identifier: AGPL-3.0-or-later
"""Middleware for monitoring (D-0099, D-0144).

``Probes`` comes first in ``MIDDLEWARE``: it answers ``/healthz``, ``/readyz`` and ``/metrics`` before the host check,
the HTTPS redirect, sessions and logins, because checks and scrapers call the pod's own address over plain HTTP.
These answers are not logged or counted.

``RequestContext`` comes next: it gives every request an ID (the proxy's ``X-Request-ID`` when it looks like one,
otherwise a new one), sends it back in ``X-Request-ID``, puts the request on the log lines written while it runs,
and at the end writes one access line and counts the request in the metrics.
"""

import hmac
import logging
import re
import time
import uuid

from django.conf import settings
from django.http import HttpRequest, HttpResponse, JsonResponse

from open_ams.observability import context, health, metrics

access_log = logging.getLogger("open_ams.requests")

REQUEST_ID_HEADER = "X-Request-ID"
_REQUEST_ID = re.compile(r"[A-Za-z0-9._-]{8,64}")


class Probes:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        if request.path == "/healthz":
            return JsonResponse({"status": "ok"})
        if request.path == "/readyz":
            problem = health.readiness()
            if problem:
                return JsonResponse({"status": "unavailable", "failing": problem}, status=503)
            return JsonResponse({"status": "ok"})
        if request.path == "/metrics":
            return self.metrics(request)
        return self.get_response(request)

    def metrics(self, request: HttpRequest) -> HttpResponse:
        token = settings.METRICS_TOKEN
        if not token:
            return HttpResponse(status=404)  # off until a token is set
        given = request.headers.get("Authorization", "").removeprefix("Bearer ").strip()
        if not hmac.compare_digest(given.encode(), token.encode()):
            response = HttpResponse(status=401)
            response["WWW-Authenticate"] = 'Bearer realm="metrics"'
            return response
        return HttpResponse(metrics.exposition(), content_type="text/plain; version=0.0.4; charset=utf-8")


class RequestContext:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        incoming = request.headers.get(REQUEST_ID_HEADER, "")
        request_id = incoming if _REQUEST_ID.fullmatch(incoming) else uuid.uuid4().hex
        request.request_id = request_id
        info = context.RequestInfo(request_id=request_id, request=request)
        token = context.current.set(info)
        started = time.perf_counter()
        try:
            response = self.get_response(request)
            seconds = time.perf_counter() - started
            match = getattr(request, "resolver_match", None)
            info.route = match.route if match else None
            static = info.route is None and request.path.startswith(settings.STATIC_URL)
            route = info.route if info.route is not None else ("static" if static else "unmatched")
            response[REQUEST_ID_HEADER] = request_id
            metrics.observe_request(request.method or "", route, response.status_code, seconds)
            if static:
                return response  # static files (WhiteNoise) are counted, not logged: a page load fetches several
            access_log.info(
                "%s %s %s",
                request.method,
                route,
                response.status_code,
                extra={
                    "fields": {
                        "method": request.method,
                        "status": response.status_code,
                        "duration_ms": round(seconds * 1000, 1),
                        "user_id": context.user_id(request, evaluate=True),
                        "api_client_id": getattr(getattr(request, "api_client", None), "pk", None),
                    }
                },
            )
            return response
        finally:
            context.current.reset(token)

    def process_view(self, request: HttpRequest, view_func, view_args, view_kwargs):
        if (info := context.current.get()) is not None and request.resolver_match:
            info.route = request.resolver_match.route
        return None
