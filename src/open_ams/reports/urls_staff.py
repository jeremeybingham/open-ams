# SPDX-License-Identifier: AGPL-3.0-or-later
"""Staff URLs of the reports module, mounted inside the Wagtail admin by ``wagtail_hooks.py``."""

from django.urls import path

from open_ams.reports import views

app_name = "open_ams_reports"
urlpatterns = [
    path("", views.IndexView.as_view(), name="index"),
    path("new/", views.EditView.as_view(), name="new"),
    path("preview/", views.preview, name="preview"),
    path("<int:pk>/", views.ReportView.as_view(), name="report"),
    path("<int:pk>/edit/", views.EditView.as_view(), name="edit"),
    path("<int:pk>/copy/", views.copy, name="copy"),
    path("<int:pk>/favourite/", views.favourite, name="favourite"),
    path("<int:pk>/delete/", views.delete, name="delete"),
    path("<int:pk>/drill/", views.DrillView.as_view(), name="drill"),
    path("<int:pk>/export/<str:kind>/", views.export, name="export"),
    path("runs/<int:pk>/", views.RunView.as_view(), name="run"),
    path("runs/<int:pk>/export/<str:kind>/", views.run_export, name="run_export"),
]
