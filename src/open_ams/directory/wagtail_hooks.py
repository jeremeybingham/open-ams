# SPDX-License-Identifier: AGPL-3.0-or-later
from django.urls import include, path
from wagtail import hooks


@hooks.register("register_admin_urls")
def register_urls() -> list:
    return [path("directory/", include("open_ams.directory.urls_staff"))]
