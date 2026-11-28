# SPDX-License-Identifier: AGPL-3.0-or-later
"""Letters and certificates in the member portal (D-0142, D-0169).

``document_list`` shows, for each kind, the documents the member may get today (or why not, for good standing) and
the documents they already have. Getting one (``document_get``, a POST) issues it, or gives back the copy issued
today, and downloads it. ``document_file`` downloads one of their own documents. Everything reads through the
permission service with the ``member(user)`` subject; getting a document is the member's edit on the ``kind`` field.
"""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from open_ams.documents import registry, service
from open_ams.documents.models import Document
from open_ams.memberships.models import association_today
from open_ams.people.models import Person
from open_ams.permissions import Subject, can_edit, can_see, member, scoped

SEEN = ("kind", "title", "issued_on", "check_code", "withdrawn_at")


def _own(request: HttpRequest) -> tuple[Subject, Person | None]:
    subject = member(request.user)
    return subject, scoped(subject, "people", Person.objects.all()).first()


@login_required
def document_list(request: HttpRequest) -> HttpResponse:
    subject, person = _own(request)
    if person is None:
        return render(request, "portal/no_record.html", {"page_title": _("No member record")})
    visible = all(can_see(subject, "documents", f) for f in SEEN)
    rows = scoped(subject, "documents", Document.objects.all()) if visible else Document.objects.none()
    available = []
    if visible and can_edit(subject, "documents", "kind"):
        today = association_today()
        for kind in registry.kinds():
            offers = kind.offers(person, today)
            reasons = kind.explain(person, today) if kind.explain and not offers else []
            available.append({"kind": kind, "offers": offers, "reasons": reasons})
    rows = list(rows.order_by("-issued_on", "-pk"))
    return render(
        request, "documents/portal/list.html", {"page_title": _("My documents"), "available": available, "rows": rows}
    )


@login_required
@require_POST
def document_get(request: HttpRequest) -> HttpResponse:
    subject, person = _own(request)
    if person is None or not can_edit(subject, "documents", "kind"):
        raise Http404
    try:
        document = service.issue(
            request.POST.get("kind", ""), person, request.POST.get("offer", ""), by=request.user,
            base_url=request.build_absolute_uri("/"),
        )  # fmt: skip
    except ValidationError as error:
        messages.error(request, " ".join(error.messages))
        return redirect("documents_portal:list")
    return redirect("documents_portal:file", document.uuid)


@login_required
def document_file(request: HttpRequest, uuid: str) -> HttpResponse:
    subject, person = _own(request)
    if person is None or not all(can_see(subject, "documents", f) for f in SEEN):
        raise Http404
    found = scoped(subject, "documents", Document.objects.all()).filter(uuid=uuid).first()
    if found is None or not found.file:
        raise Http404
    return service.pdf_response(found.file, service.file_name(found))
