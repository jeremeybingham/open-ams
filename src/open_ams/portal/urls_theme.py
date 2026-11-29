# SPDX-License-Identifier: AGPL-3.0-or-later
from django.urls import path

from open_ams.portal import theme_views

app_name = "theme"

urlpatterns = [
    path("theme.css", theme_views.stylesheet, name="css"),
    path("fonts/<slug:slot>", theme_views.font, name="font"),
]
