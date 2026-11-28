# SPDX-License-Identifier: AGPL-3.0-or-later
"""Staff URLs of the documents module, mounted inside the Wagtail admin by ``wagtail_hooks.py``."""

from django.urls import path

from open_ams.documents import views

app_name = "open_ams_documents"
urlpatterns = [
    path("issue/<int:person_pk>/", views.issue, name="issue"),
    path("<int:pk>/", views.DocumentView.as_view(), name="document"),
    path("<int:pk>/file/", views.document_file, name="document_file"),
    path("batches/", views.BatchListView.as_view(), name="batches"),
    path("batches/new/", views.BatchCreateView.as_view(), name="batch_new"),
    path("batches/<int:pk>/", views.BatchView.as_view(), name="batch"),
    path("batches/<int:pk>/file/", views.batch_file, name="batch_file"),
]
