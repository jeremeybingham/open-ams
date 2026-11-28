# SPDX-License-Identifier: AGPL-3.0-or-later
"""Staff URLs of the lists module, mounted inside the Wagtail admin by ``wagtail_hooks.py``."""

from django.urls import path

from open_ams.lists import views

app_name = "open_ams_lists"
urlpatterns = [
    path("", views.IndexView.as_view(), name="index"),
    path("new/", views.EditView.as_view(), name="new"),
    path("<int:pk>/", views.ListView.as_view(), name="list"),
    path("<int:pk>/edit/", views.EditView.as_view(), name="edit"),
    path("<int:pk>/delete/", views.delete, name="delete"),
    path("<int:pk>/snapshot/", views.snapshot, name="snapshot"),
    path("<int:pk>/export/<str:kind>/", views.export, name="export"),
    path("<int:pk>/action/<str:key>/", views.ActionView.as_view(), name="action"),
]
