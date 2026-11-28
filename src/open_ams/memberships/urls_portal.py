# SPDX-License-Identifier: AGPL-3.0-or-later
"""Portal URLs of the memberships module, mounted under ``/portal/memberships/`` (D-0142)."""

from django.urls import path

from open_ams.memberships import portal

app_name = "memberships_portal"
urlpatterns = [
    path("apply/", portal.apply_list, name="apply_list"),
    path("apply/<slug:code>/", portal.apply, name="apply"),
]
