# SPDX-License-Identifier: AGPL-3.0-or-later
from django.urls import path

from open_ams.portal import views

app_name = "portal"

urlpatterns = [
    path("", views.home, name="home"),
    path("profile/", views.profile_page, name="profile"),
    path("profile/details/", views.edit_details, name="edit_details"),
    path("profile/<slug:kind_key>/add/", views.edit_contact, name="add_contact"),
    path("profile/<slug:kind_key>/<int:pk>/", views.edit_contact, name="edit_contact"),
    path("profile/<slug:kind_key>/<int:pk>/remove/", views.remove_contact, name="remove_contact"),
]
