# SPDX-License-Identifier: AGPL-3.0-or-later
"""Staff URLs of the API module, mounted inside the Wagtail admin by ``wagtail_hooks.py``."""

from django.urls import path

from open_ams.api import views

app_name = "open_ams_api"
urlpatterns = [
    path("", views.IndexView.as_view(), name="index"),
    path("new/", views.NewView.as_view(), name="new"),
    path("<int:pk>/", views.ClientView.as_view(), name="client"),
    path("<int:pk>/revoke/", views.revoke, name="revoke"),
]
