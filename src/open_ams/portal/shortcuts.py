# SPDX-License-Identifier: AGPL-3.0-or-later
"""What a portal page answers when the login has no person record (D-0142): staff go to the staff shell, everyone
else sees a page that says so. allauth sends every login to the portal after a staff member sets up a second factor,
so this is where staff without a member record would otherwise land (#120)."""

from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.utils.translation import gettext as _

from open_ams.accounts.middleware import is_staff_login


def no_record(request: HttpRequest) -> HttpResponse:
    if is_staff_login(request.user):
        return redirect("wagtailadmin_home")
    return render(request, "portal/no_record.html", {"page_title": _("No member record")})
