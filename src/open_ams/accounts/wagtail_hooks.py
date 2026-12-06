# SPDX-License-Identifier: AGPL-3.0-or-later
"""The accounts module's staff actions inside the Wagtail admin (#183)."""

from django.urls import include, path
from wagtail import hooks


@hooks.register("register_admin_urls")
def register_urls() -> list:
    return [path("logins/", include("open_ams.accounts.urls_staff"))]
