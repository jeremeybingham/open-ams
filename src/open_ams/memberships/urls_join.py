# SPDX-License-Identifier: AGPL-3.0-or-later
"""Public URLs of the memberships module, mounted at ``/join/`` (#183): joining online by application."""

from django.urls import path

from open_ams.memberships import signup

app_name = "memberships_join"
urlpatterns = [
    path("", signup.join_list, name="list"),
    path("<slug:code>/", signup.join_start, name="start"),
    path("<slug:code>/confirm/", signup.join_confirm, name="confirm"),
]
