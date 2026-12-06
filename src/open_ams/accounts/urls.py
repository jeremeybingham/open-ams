# SPDX-License-Identifier: AGPL-3.0-or-later
"""Public URLs of the accounts module: the invitation link (#183)."""

from django.urls import path, reverse

from open_ams.accounts import views

app_name = "accounts"
urlpatterns = [path("<str:token>/", views.accept_invitation, name="invitation")]


def invitation_path(token: str) -> str:
    return reverse("accounts:invitation", args=[token])
