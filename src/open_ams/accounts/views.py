# SPDX-License-Identifier: AGPL-3.0-or-later
"""The invitation link (#183, D-0201): the person sets a password or chooses to sign in by emailed code, and lands in
the portal (or where the invitation says). Opening the link changes nothing: only the form's post uses the invitation,
so a mail scanner that opens links does not use it up."""

from django import forms
from django.contrib.auth import login
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from open_ams.accounts import invitations

BACKEND = "django.contrib.auth.backends.ModelBackend"


class PasswordForm(forms.Form):
    password1 = forms.CharField(
        label=gettext_lazy("Password"),
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
        required=False,
    )
    password2 = forms.CharField(
        label=gettext_lazy("Password again"),
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
        required=False,
    )

    def __init__(self, *args, skip: bool = False, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.skip = skip

    def clean(self) -> dict:
        data = super().clean()
        if self.skip:
            return data
        first, second = data.get("password1", ""), data.get("password2", "")
        if not first:
            raise ValidationError(_("Choose a password, or sign in with a code instead."))
        if first != second:
            self.add_error("password2", _("The two passwords are not the same."))
        else:
            try:
                validate_password(first)
            except ValidationError as error:
                self.add_error("password1", error)
        return data


def landing(request: HttpRequest, invitation) -> str:
    target = invitation.next_path
    if target and url_has_allowed_host_and_scheme(target, allowed_hosts={request.get_host()}):
        return target
    return "portal:home"


@never_cache
@require_http_methods(["GET", "POST"])
def accept_invitation(request: HttpRequest, token: str) -> HttpResponse:
    invitation = invitations.find(token)
    if invitation is None:
        return render(request, "accounts/invitation_invalid.html", {"page_title": _("Invitation")}, status=410)
    skip = "skip" in request.POST
    form = PasswordForm(request.POST or None, skip=skip)
    if request.method == "POST" and form.is_valid():
        try:
            user = invitations.accept(invitation, password=None if skip else form.cleaned_data["password1"])
        except ValidationError:
            return render(request, "accounts/invitation_invalid.html", {"page_title": _("Invitation")}, status=410)
        login(request, user, backend=BACKEND)
        return redirect(landing(request, invitation))
    context = {"page_title": _("Set up your login"), "form": form, "address": invitations.address_of(invitation.person)}
    return render(request, "accounts/invitation.html", context)
