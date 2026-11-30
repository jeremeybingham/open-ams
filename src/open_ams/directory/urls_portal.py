# SPDX-License-Identifier: AGPL-3.0-or-later
from django.urls import path

from open_ams.directory import portal

app_name = "directory_portal"
urlpatterns = [
    path("", portal.directory, name="directory"),
    path("listing/", portal.change_listing, name="listing"),
]
