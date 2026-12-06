# SPDX-License-Identifier: AGPL-3.0-or-later
"""The login panel on the member page and its actions (#183, D-0201): whether the person has a portal login and when
it was last used, an invitation (sent again replaces the old one), and disabling or enabling the login. Every action
goes through ``open_ams.accounts.invitations``, which checks the permissions and the record scope."""

from typing import Any

from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy
from django.views.decorators.http import require_POST

from open_ams.accounts import invitations
from open_ams.people.models import Person
from open_ams.people.staff import MemberPanel, register_member_panel
from open_ams.people.staff_edit import find, record_url
from open_ams.permissions import can, staff


def login_panel(request: HttpRequest, person: Person) -> dict[str, Any] | None:
    subject = staff(request.user)
    if not can(subject, "people.view_person"):
        return None
    user = person.account
    managed = user is not None and not (user.is_staff or user.is_superuser)
    waiting = invitations.pending(person)
    return {
        "person": person,
        "user": user,
        "last_login": user.last_login if user else None,
        "active": user.is_active if user else None,
        "invitation": waiting,
        "can_invite": user is None and can(subject, invitations.ADD),
        "can_manage": managed and can(subject, invitations.MANAGE),
        "invite_url": reverse("open_ams_accounts:invite", args=[person.pk]),
        "disable_url": reverse("open_ams_accounts:disable", args=[person.pk]),
        "enable_url": reverse("open_ams_accounts:enable", args=[person.pk]),
    }


def register() -> None:
    register_member_panel(
        MemberPanel("login", gettext_lazy("Portal login"), "accounts/staff/login_panel.html", login_panel, order=8)
    )


def _act(request: HttpRequest, pk: int, action: Any, done: str) -> HttpResponse:
    subject = staff(request.user)
    if not can(subject, "people.view_person"):
        raise PermissionDenied
    person = find(subject, Person, pk)
    try:
        action(person, subject)
    except ValidationError as error:
        messages.error(request, " ".join(error.messages))
    except PermissionDenied:
        messages.error(request, _("You may not do this."))
    else:
        messages.success(request, done)
    return redirect(record_url(person))


@require_POST
def invite(request: HttpRequest, pk: int) -> HttpResponse:
    def send(person: Person, subject: Any) -> None:
        invitations.invite(person, by=subject, base_url=invitations.base_url_for(request))

    return _act(request, pk, send, _("Invitation sent."))


@require_POST
def disable(request: HttpRequest, pk: int) -> HttpResponse:
    return _act(request, pk, lambda person, subject: invitations.disable(person, by=subject), _("Login disabled."))


@require_POST
def enable(request: HttpRequest, pk: int) -> HttpResponse:
    return _act(request, pk, lambda person, subject: invitations.enable(person, by=subject), _("Login enabled."))
