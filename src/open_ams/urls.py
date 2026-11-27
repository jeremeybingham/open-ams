# SPDX-License-Identifier: AGPL-3.0-or-later
from django.urls import include, path
from wagtail.admin import urls as wagtailadmin_urls

urlpatterns: list = [
    # The staff shell (D-0017): Wagtail admin, with each module's own screens inside it (their wagtail_hooks.py).
    path("admin/", include(wagtailadmin_urls)),
]
