# SPDX-License-Identifier: AGPL-3.0-or-later
"""Staff URLs of the imports (#184), mounted inside the Wagtail admin by ``wagtail_hooks.py``."""

from django.urls import path

from open_ams.imports import views

app_name = "open_ams_imports"
urlpatterns = [
    path("", views.RunListView.as_view(), name="index"),
    path("new/", views.UploadView.as_view(), name="new"),
    path("<int:pk>/", views.RunView.as_view(), name="run"),
    path("<int:pk>/rows/", views.RowsView.as_view(), name="rows"),
    path("<int:pk>/report/", views.report_file, name="report"),
]
