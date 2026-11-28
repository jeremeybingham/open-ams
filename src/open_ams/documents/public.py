# SPDX-License-Identifier: AGPL-3.0-or-later
"""The public check page (D-0043, D-0169): anyone with a document's check code sees whether it is real.

It shows only the name on the document, its kind, the day it was issued and whether it is valid (or was withdrawn),
nothing more. No login; pages are not indexed by search engines. The codes are 12 random characters, too many to
guess.
"""

from django import forms
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from open_ams.documents.models import Document, normalize_code


class CheckForm(forms.Form):
    code = forms.CharField(
        label=gettext_lazy("Check code"), max_length=40,
        help_text=gettext_lazy("The code printed at the foot of the letter or certificate."),
    )  # fmt: skip


def _page(request: HttpRequest, context: dict) -> HttpResponse:
    response = render(request, "documents/public/check.html", {"page_title": _("Check a document"), **context})
    response["X-Robots-Tag"] = "noindex, nofollow"
    response["Cache-Control"] = "no-store"
    return response


def check_form(request: HttpRequest) -> HttpResponse:
    form = CheckForm(request.GET or None)
    if form.is_bound and form.is_valid():
        return redirect("documents_check:code", normalize_code(form.cleaned_data["code"]) or "-")
    return _page(request, {"form": form})


def check_code(request: HttpRequest, code: str) -> HttpResponse:
    code = normalize_code(code)
    found = Document.objects.filter(check_code=code).only(
        "kind", "name", "issued_on", "withdrawn_at", "check_code"
    ).first() if code else None  # fmt: skip
    return _page(request, {"form": CheckForm(), "searched": True, "document": found})
