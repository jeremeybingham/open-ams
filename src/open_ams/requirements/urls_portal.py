# SPDX-License-Identifier: AGPL-3.0-or-later
"""Portal URLs of the requirements module, mounted under ``/portal/requirements/`` (D-0142)."""

from django.urls import path

from open_ams.requirements import portal

app_name = "requirements_portal"
urlpatterns = [
    path("status/", portal.requirement_list, name="requirement_list"),
    path("evidence/", portal.evidence_list, name="evidence_list"),
    path("evidence/send/", portal.evidence_submit, name="evidence_submit"),
    path("evidence/<uuid:uuid>/file/", portal.evidence_file, name="evidence_file"),
]
