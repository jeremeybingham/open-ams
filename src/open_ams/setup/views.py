# SPDX-License-Identifier: AGPL-3.0-or-later
"""The setup screen at ``/setup/`` (D-0206). Open only while setup is unfinished, and only to a browser that came
with the setup link's token: the token is checked once, kept in the session, and dropped from the address."""

from django.contrib.auth import login
from django.core.exceptions import ValidationError
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from open_ams.people import federation
from open_ams.people.forms import custom_errors
from open_ams.setup import service
from open_ams.setup.forms import SetupForm

SESSION_KEY = "open_ams_setup"
BACKEND = "django.contrib.auth.backends.ModelBackend"


@never_cache
@require_http_methods(["GET", "POST"])
def start(request: HttpRequest) -> HttpResponse:
    if service.is_finished():
        raise Http404
    token = request.GET.get("token", "")
    if token:
        if not service.token_ok(token):
            return _refused(request)
        request.session[SESSION_KEY] = True
        return redirect("setup:start")
    if not request.session.get(SESSION_KEY):
        return _refused(request)
    locked = federation.environment_details()
    association = federation.this_association()
    ask_staff = not service.staff_ready()
    form = SetupForm(
        request.POST or None, initial=federation.details_of(association), locked=locked, ask_staff=ask_staff
    )
    if request.method == "POST" and form.is_valid():
        password = form.cleaned_data.get("password1") or None
        try:
            user = service.complete(association=form.association_values(), staff=form.staff_values(), password=password)
        except ValidationError as error:
            custom_errors(form, error)
        else:
            request.session.pop(SESSION_KEY, None)
            if user is not None:
                login(request, user, backend=BACKEND)
                return redirect("wagtailadmin_home")
            return render(request, "setup/done.html", {"page_title": _("Setup finished")})
    context = {"page_title": _("Set up this install"), "form": form, "ask_staff": ask_staff, "locked": bool(locked)}
    return render(request, "setup/setup.html", context)


def _refused(request: HttpRequest) -> HttpResponse:
    return render(request, "setup/refused.html", {"page_title": _("Set up this install")}, status=403)
