# SPDX-License-Identifier: AGPL-3.0-or-later
"""Staff URLs of the directory, mounted inside the Wagtail admin by ``wagtail_hooks.py``."""

from django.urls import path

from open_ams.directory import staff

app_name = "open_ams_directory"
urlpatterns = [path("listing/<int:person_pk>/", staff.change, name="change")]
