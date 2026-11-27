# SPDX-License-Identifier: AGPL-3.0-or-later
"""Staff URLs of the people module, mounted inside the Wagtail admin by ``wagtail_hooks.py``."""

from django.urls import path

from open_ams.people import views

app_name = "open_ams_people"
urlpatterns = [
    path("", views.PeopleListView.as_view(), name="list"),
    path("results/", views.PeopleListView.as_view(results_only=True), name="list_results"),
    path("<int:pk>/", views.MemberPageView.as_view(), name="member"),
]
