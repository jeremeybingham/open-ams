# SPDX-License-Identifier: AGPL-3.0-or-later
"""The snippet other sites embed (D-0193): the public fields only, in a page made to sit in an iframe. Only the
sites the setting names may frame it (CSP ``frame-ancestors``); without a public field it is not found."""

from django.conf import settings
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import render
from django.utils.csp import CSP
from django.utils.translation import gettext as _
from django.views.decorators.clickjacking import xframe_options_exempt

from open_ams.directory import service
from open_ams.directory.portal import page_context


@xframe_options_exempt
def embed(request: HttpRequest) -> HttpResponse:
    config = service.settings()
    if not service.is_public(config):
        raise Http404
    context = page_context(request, public=True)
    context["page_title"] = _("Member directory")
    response = render(request, "directory/embed.html", context)
    response._csp_config = {**settings.SECURE_CSP, "frame-ancestors": [CSP.SELF, *config.origins]}
    response["Cache-Control"] = "private, no-store"
    return response
