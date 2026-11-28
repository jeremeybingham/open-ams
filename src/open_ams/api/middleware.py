# SPDX-License-Identifier: AGPL-3.0-or-later
"""The API call log (D-0107, D-0108): every request under ``/api/`` becomes an ``ApiCall`` (client, method, route,
status, time), including calls with no token or one not accepted. The route is the URL pattern, never the path
(D-0099); the client's ID also goes on the request's access line."""

import logging
import time

from django.http import HttpRequest, HttpResponse

from open_ams.api.models import ApiCall

logger = logging.getLogger(__name__)


class CallLog:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        if not request.path.startswith("/api/"):
            return self.get_response(request)
        started = time.perf_counter()
        response = self.get_response(request)
        match = getattr(request, "resolver_match", None)
        client = getattr(request, "api_client", None)
        try:
            ApiCall.objects.create(
                client=client,
                method=(request.method or "")[:10],
                route=(match.route if match else "unmatched")[:200],
                status=response.status_code,
                duration_ms=round((time.perf_counter() - started) * 1000),
            )
        except Exception as error:  # the answer still goes out; the gap shows in the log
            logger.error("API call not logged: %s", type(error).__name__)
        return response
