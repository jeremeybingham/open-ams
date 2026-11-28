# SPDX-License-Identifier: AGPL-3.0-or-later
"""Staff URLs of the requirements module, mounted inside the Wagtail admin by ``wagtail_hooks.py``."""

from django.urls import path

from open_ams.requirements import views

app_name = "open_ams_requirements"
urlpatterns = [
    path("credentials/add/<int:person_pk>/", views.CredentialAddView.as_view(), name="credential_add"),
    path("credentials/<int:pk>/", views.CredentialEditView.as_view(), name="credential"),
]
