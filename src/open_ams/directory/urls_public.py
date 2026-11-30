# SPDX-License-Identifier: AGPL-3.0-or-later
from django.urls import path

from open_ams.directory import embed

app_name = "directory_public"
urlpatterns = [path("embed/", embed.embed, name="embed")]
