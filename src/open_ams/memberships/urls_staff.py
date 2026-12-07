# SPDX-License-Identifier: AGPL-3.0-or-later
"""Staff URLs of the memberships module, mounted inside the Wagtail admin by ``wagtail_hooks.py``."""

from django.urls import path

from open_ams.memberships import staff_edit, views
from open_ams.people.models import Organization

app_name = "open_ams_memberships"
urlpatterns = [
    path("add/person/<int:pk>/", staff_edit.MembershipAddView.as_view(), name="add_for_person"),
    path(
        "add/organization/<int:pk>/",
        staff_edit.MembershipAddView.as_view(model=Organization),
        name="add_for_organization",
    ),
    path("applications/start/person/<int:pk>/", staff_edit.ApplicationTypeView.as_view(), name="application_type"),
    path(
        "applications/start/person/<int:pk>/<slug:code>/",
        staff_edit.ApplicationStartView.as_view(),
        name="application_start",
    ),
    path("<int:pk>/terms/add/", staff_edit.TermAddView.as_view(), name="term_add"),
    path("<int:pk>/renew/", staff_edit.TermAddView.as_view(renew=True), name="renew"),
    path("terms/<int:pk>/", staff_edit.TermEditView.as_view(), name="term_edit"),
    path("<int:pk>/status/", views.MembershipStatusView.as_view(), name="status"),
    path("batches/", views.BatchListView.as_view(), name="batches"),
    path("batches/new/", views.BatchCreateView.as_view(), name="batch_new"),
    path("batches/<int:pk>/", views.BatchView.as_view(), name="batch"),
    path("applications/", views.ApplicationListView.as_view(), name="applications"),
    path("applications/<int:pk>/", views.ApplicationView.as_view(), name="application"),
]
