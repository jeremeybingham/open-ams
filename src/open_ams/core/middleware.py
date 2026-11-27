# SPDX-License-Identifier: AGPL-3.0-or-later
"""The Content Security Policy (D-0100, D-0102, D-0143): Django's own middleware, with a looser policy for the staff
shell.

Every page gets ``SECURE_CSP``: scripts and styles only from our own files, no inline code. The Wagtail admin still
writes some inline scripts (date widgets, inline panels, workflow actions), so pages under ``STAFF_CSP_PATH`` get
``STAFF_CSP`` instead, which allows inline scripts and styles there and nothing else. A view that needs its own
policy (a payment page, later) sets it with ``django.views.decorators.csp.csp_override``; that always wins.
"""

from django.conf import settings
from django.http import HttpRequest, HttpResponse
from django.middleware.csp import ContentSecurityPolicyMiddleware

_UNSET = object()


class ContentSecurityPolicy(ContentSecurityPolicyMiddleware):
    def process_response(self, request: HttpRequest, response: HttpResponse) -> HttpResponse:
        if getattr(response, "_csp_config", _UNSET) is _UNSET and request.path.startswith(settings.STAFF_CSP_PATH):
            response._csp_config = settings.STAFF_CSP
        return super().process_response(request, response)
