# SPDX-License-Identifier: AGPL-3.0-or-later
"""Staff URLs of the accounts module, mounted inside the Wagtail admin by ``wagtail_hooks.py``."""

from django.urls import path

from open_ams.accounts import staff

app_name = "open_ams_accounts"
urlpatterns = [
    path("people/<int:pk>/invite/", staff.invite, name="invite"),
    path("people/<int:pk>/disable/", staff.disable, name="disable"),
    path("people/<int:pk>/enable/", staff.enable, name="enable"),
]
