# SPDX-License-Identifier: AGPL-3.0-or-later
"""Staff URLs of the work queue, mounted inside the Wagtail admin by ``wagtail_hooks.py``."""

from django.urls import path

from open_ams.attention import views

app_name = "open_ams_attention"
urlpatterns = [path("", views.QueueView.as_view(), name="queue")]
