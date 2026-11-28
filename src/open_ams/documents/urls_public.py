# SPDX-License-Identifier: AGPL-3.0-or-later
"""The public check page, mounted at ``/check/`` (D-0169)."""

from django.urls import path

from open_ams.documents import public

app_name = "documents_check"
urlpatterns = [
    path("", public.check_form, name="form"),
    path("<str:code>/", public.check_code, name="code"),
]
