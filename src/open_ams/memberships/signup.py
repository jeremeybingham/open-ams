# SPDX-License-Identifier: AGPL-3.0-or-later
"""Joining online by application (#183, D-0201, D-0141): the one way a visitor gets a login without staff.

``/join/`` lists the membership types that take online applications; ``/join/<code>/`` asks for a name and an email
address and sends a six-digit code to that address; ``/join/<code>/confirm/`` takes the code. A visitor who proves the
address gets a person record and a login (signed in, no password: they use emailed codes, or set one in their
profile) and lands in the application form. Nothing is stored before the code is right: the details wait in the
session, so a mistyped or abused address leaves no records. A possible duplicate of an existing person is flagged for
staff (D-0030), never merged. An address that is already a login is sent to the login page. General signup stays
closed (``AccountAdapter.is_open_for_signup``).

Limits: a few codes an hour per client address and per email address, a few tries per code, ten minutes to use it.
"""

import hashlib
import hmac
import logging
import secrets
import time
from typing import Any

from django import forms
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy
from django.views.decorators.cache import never_cache

from open_ams import notifications
from open_ams.accounts import invitations
from open_ams.memberships import applications
from open_ams.people.duplicates import flag_duplicates
from open_ams.people.models import ContactKind, ContactType, EmailAddress, Person

log = logging.getLogger(__name__)

SESSION_KEY = "join"
CODE_SECONDS = 10 * 60
MAX_TRIES = 5
MAX_CODES_PER_HOUR = 5
HONEYPOT = "website-url"  # the name the website's forms use too; robots fill it in, people never see it


class JoinForm(forms.Form):
    given_name = forms.CharField(label=gettext_lazy("First name"), max_length=100)
    family_name = forms.CharField(label=gettext_lazy("Last name"), max_length=100)
    email = forms.EmailField(label=gettext_lazy("Email address"))


class CodeForm(forms.Form):
    code = forms.CharField(
        label=gettext_lazy("Code from the email"),
        max_length=6,
        widget=forms.TextInput(attrs={"inputmode": "numeric", "autocomplete": "one-time-code"}),
    )


def _digest(value: str) -> str:
    return hashlib.sha256(f"{settings.SECRET_KEY}:{value}".encode()).hexdigest()


def _client(request: HttpRequest) -> str:
    from allauth.account.adapter import get_adapter

    try:
        return get_adapter(request).get_client_ip(request) or ""
    except Exception:  # an unusable address setting must not stop a visitor; the email limit still applies
        return ""


def _over_limit(request: HttpRequest, email: str) -> bool:
    """Count this request for the client and the address; True once either is over the hourly limit."""
    window = int(time.time() // 3600)
    over = False
    for key in (f"join-ip:{_digest(_client(request))}:{window}", f"join-email:{_digest(email.lower())}:{window}"):
        cache.add(key, 0, 3600)
        try:
            used = cache.incr(key)
        except ValueError:
            cache.set(key, 1, 3600)
            used = 1
        over = over or used > MAX_CODES_PER_HOUR
    return over


def _type(code: str):
    membership_type = applications.open_types().filter(code=code).first()
    if membership_type is None:
        raise Http404
    return membership_type


def _page(request: HttpRequest, template: str, title: str, **context: Any) -> HttpResponse:
    return render(request, template, {"page_title": title, **context})


@never_cache
def join_list(request: HttpRequest) -> HttpResponse:
    if request.user.is_authenticated:
        return redirect("memberships_portal:apply_list")
    types = list(applications.open_types().order_by("label"))
    if len(types) == 1:
        return redirect("memberships_join:start", code=types[0].code)
    return _page(request, "memberships/join/list.html", _("Join"), types=types)


@never_cache
def join_start(request: HttpRequest, code: str) -> HttpResponse:
    membership_type = _type(code)
    if request.user.is_authenticated:
        return redirect("memberships_portal:apply", code=code)
    form = JoinForm(request.POST or None)
    limited = False
    if request.method == "POST":
        if request.POST.get(HONEYPOT):
            return redirect("memberships_join:confirm", code=code)  # a robot learns nothing
        if form.is_valid():
            email = form.cleaned_data["email"]
            if _over_limit(request, email):
                limited = True
            else:
                digits = f"{secrets.randbelow(10**6):06d}"
                request.session[SESSION_KEY] = {
                    "type": code,
                    "given_name": form.cleaned_data["given_name"].strip(),
                    "family_name": form.cleaned_data["family_name"].strip(),
                    "email": email,
                    "code": _digest(digits),
                    "expires": time.time() + CODE_SECONDS,
                    "tries": 0,
                }
                notifications.send("accounts.signup_code", to=email, data={"code": digits})
                return redirect("memberships_join:confirm", code=code)
    context = {"membership_type": membership_type, "form": form, "honeypot": HONEYPOT}
    response = _page(
        request,
        "memberships/join/start.html",
        _("Join: %(type)s") % {"type": membership_type.label},
        **context,
        limited=limited,
    )
    response.status_code = 429 if limited else 200
    return response


def _pending(request: HttpRequest, code: str) -> dict[str, Any] | None:
    waiting = request.session.get(SESSION_KEY)
    if not waiting or waiting.get("type") != code or waiting["expires"] < time.time() or waiting["tries"] >= MAX_TRIES:
        return None
    return waiting


@never_cache
def join_confirm(request: HttpRequest, code: str) -> HttpResponse:
    membership_type = _type(code)
    waiting = _pending(request, code)
    if waiting is None:
        request.session.pop(SESSION_KEY, None)
        messages.error(request, _("The code is no longer valid. Please start again."))
        return redirect("memberships_join:start", code=code)
    form = CodeForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        if hmac.compare_digest(_digest(form.cleaned_data["code"].strip()), waiting["code"]):
            return _finish(request, membership_type, waiting)
        waiting["tries"] += 1
        request.session[SESSION_KEY] = waiting
        form.add_error("code", _("That code is not right."))
    context = {"membership_type": membership_type, "form": form, "email": waiting["email"]}
    return _page(request, "memberships/join/confirm.html", _("Confirm your email address"), **context)


def _finish(request: HttpRequest, membership_type, waiting: dict[str, Any]) -> HttpResponse:
    """The address is proved: make the person and the login and send them to the application."""
    from open_ams.accounts.models import User

    request.session.pop(SESSION_KEY, None)
    email = waiting["email"]
    if User.objects.filter(email__iexact=email).exists():
        messages.info(request, _("You already have a login with this address. Sign in to apply."))
        return redirect(
            f"{reverse('account_login')}?next={reverse('memberships_portal:apply', args=[membership_type.code])}"
        )
    with transaction.atomic():
        person = Person(given_name=waiting["given_name"], family_name=waiting["family_name"])
        person.full_clean()
        person.save()
        kind = ContactType.objects.filter(kind=ContactKind.EMAIL).order_by("order", "pk").first()
        if kind is not None:
            row = EmailAddress(person=person, email=email, type=kind, is_preferred=True)
            row.full_clean()
            row.save()
        flag_duplicates(person)
        try:
            user = invitations.create_login(person, email)
        except ValidationError:  # someone made a login with this address a moment ago
            transaction.set_rollback(True)
            messages.info(request, _("You already have a login with this address. Sign in to apply."))
            return redirect("account_login")
    login(request, user, backend="django.contrib.auth.backends.ModelBackend")
    log.info("online signup by application", extra={"fields": {"person": person.pk, "type": membership_type.pk}})
    messages.success(request, _("Your email address is confirmed. Please fill in your application."))
    return redirect("memberships_portal:apply", code=membership_type.code)
