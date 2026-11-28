# SPDX-License-Identifier: AGPL-3.0-or-later
"""Staff URLs of the requirements module, mounted inside the Wagtail admin by ``wagtail_hooks.py``."""

from django.urls import path

from open_ams.requirements import views

app_name = "open_ams_requirements"
urlpatterns = [
    path("credentials/add/<int:person_pk>/", views.CredentialAddView.as_view(), name="credential_add"),
    path("credentials/<int:pk>/", views.CredentialEditView.as_view(), name="credential"),
    path("evidence/add/<int:person_pk>/", views.EvidenceAddView.as_view(), name="evidence_add"),
    path("evidence/<int:pk>/", views.EvidenceEditView.as_view(), name="evidence"),
    path("evidence/<int:pk>/file/", views.evidence_file, name="evidence_file"),
    path("exemptions/add/<int:person_pk>/", views.ExemptionAddView.as_view(), name="exemption_add"),
    path("exemptions/<int:pk>/", views.ExemptionEditView.as_view(), name="exemption"),
]
