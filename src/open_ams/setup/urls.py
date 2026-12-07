# SPDX-License-Identifier: AGPL-3.0-or-later
"""The first-run setup screen (D-0206)."""

from django.urls import path

from open_ams.setup import views

app_name = "setup"
urlpatterns = [path("", views.start, name="start")]
