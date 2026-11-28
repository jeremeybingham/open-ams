# SPDX-License-Identifier: AGPL-3.0-or-later
"""Portal URLs of the documents module, mounted under ``/portal/documents/`` (D-0142, D-0169)."""

from django.urls import path

from open_ams.documents import portal

app_name = "documents_portal"
urlpatterns = [
    path("", portal.document_list, name="list"),
    path("get/", portal.document_get, name="get"),
    path("<uuid:uuid>/", portal.document_file, name="file"),
]
