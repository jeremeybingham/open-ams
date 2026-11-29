# SPDX-License-Identifier: AGPL-3.0-or-later
"""Serving a form page (#131): the spam checks, storing the submission, telling staff.

A post over the address's rate limit is answered 429 with the form again. One caught by the honeypot or the fill
time gets the thank-you page and is not stored (``open_ams.website.spam``). A good one is stored as Wagtail's
``FormSubmission`` and each address in the form's "email staff at" gets a ``website.form_submitted`` message naming
the form and linking to its submissions; the message holds nothing that was sent, so the message record (kept two
years, D-0108) never outlives the submission's own retention.
"""

import logging

from django.conf import settings
from django.http import HttpRequest, HttpResponse
from django.template.response import TemplateResponse
from django.urls import reverse

from open_ams import notifications
from open_ams.website import spam

logger = logging.getLogger(__name__)


def serve(page, request: HttpRequest, *args, **kwargs) -> HttpResponse:
    if request.method != "POST":
        return _form(page, request, page.get_form(page=page, user=request.user))
    if spam.over_limit(request):
        response = _form(page, request, page.get_form(page=page, user=request.user), limited=True)
        response.status_code = 429
        return response
    if spam.caught(request):
        return page.render_landing_page(request, None, *args, **kwargs)
    form = page.get_form(request.POST, request.FILES, page=page, user=request.user)
    if not form.is_valid():
        return _form(page, request, form)
    submission = page.process_form_submission(form)
    tell_staff(page, submission)
    return page.render_landing_page(request, submission, *args, **kwargs)


def _form(page, request: HttpRequest, form, limited: bool = False) -> TemplateResponse:
    context = page.get_context(request)
    context.update(
        form=form,
        limited=limited,
        honeypot=spam.HONEYPOT,
        shown_at_name=spam.SHOWN_AT,
        shown_at=spam.shown_at_token(),
    )
    return TemplateResponse(request, page.get_template(request), context)


def submissions_url(page) -> str:
    path = reverse("wagtailforms:list_submissions", args=[page.pk])
    return f"{(settings.WAGTAILADMIN_BASE_URL or '').rstrip('/')}{path}"


def tell_staff(page, submission) -> None:
    for address in page.notify_addresses():
        notifications.send(
            "website.form_submitted", to=address, data={"form": page.title, "url": submissions_url(page)}
        )
    logger.info(
        "website form submitted",
        extra={
            "fields": {"page_id": page.pk, "submission_id": submission.pk, "notified": len(page.notify_addresses())}
        },
    )
