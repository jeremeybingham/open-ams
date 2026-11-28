# SPDX-License-Identifier: AGPL-3.0-or-later
"""Staff URLs of the reports module, mounted inside the Wagtail admin by ``wagtail_hooks.py``."""

from django.urls import path

from open_ams.reports import dashboard_views, publish_views, views

app_name = "open_ams_reports"
urlpatterns = [
    path("", views.IndexView.as_view(), name="index"),
    path("new/", views.EditView.as_view(), name="new"),
    path("dashboard/", dashboard_views.ArrangeView.as_view(), name="dashboard"),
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
    path("published/", publish_views.IndexView.as_view(), name="published"),
    path("published/new/", publish_views.NewView.as_view(), name="publish"),
    path("published/<int:pk>/", publish_views.PublicationView.as_view(), name="publication"),
    path("published/<int:pk>/secret/", publish_views.secret, name="publication_secret"),
    path("published/<int:pk>/take-over/", publish_views.take_over, name="publication_take_over"),
    path("published/<int:pk>/unpublish/", publish_views.unpublish, name="publication_unpublish"),
    path("published/<int:pk>/webhooks/", publish_views.add_webhook, name="publication_add_webhook"),
    path(
        "published/<int:pk>/webhooks/<int:target>/remove/",
        publish_views.remove_webhook,
        name="publication_remove_webhook",
    ),
    path(
        "published/<int:pk>/deliveries/<int:delivery>/retry/",
        publish_views.retry_delivery,
        name="publication_retry_delivery",
    ),
]
