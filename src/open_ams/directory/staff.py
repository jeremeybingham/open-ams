# SPDX-License-Identifier: AGPL-3.0-or-later
"""The directory panel on the member page (D-0193): whether the person is listed, and the opt-out staff may set or
remove for them. A staff opt-out stays until staff remove it; the member cannot undo it from the portal."""

from typing import Any

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import redirect
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy
from django.views.decorators.http import require_POST

from open_ams.directory import service
from open_ams.directory.models import OptOut
from open_ams.people.models import Person
from open_ams.people.staff import MemberPanel, register_member_panel
from open_ams.permissions import can, scoped, staff

VIEW, ADD, DELETE = "directory.view_optout", "directory.add_optout", "directory.delete_optout"


def panel(request: HttpRequest, person: Any) -> dict[str, Any] | None:
    subject = staff(request.user)
    if not can(subject, VIEW):
        return None
    opted = OptOut.objects.filter(person=person).first()
    return {
        "on": service.is_on(),
        "listed": service.is_listed(person),
        "opted_out": opted,
        "can_add": opted is None and can(subject, ADD),
        "can_remove": opted is not None and can(subject, DELETE),
    }


@require_POST
def change(request: HttpRequest, person_pk: int) -> HttpResponse:
    subject = staff(request.user)
    listed = request.POST.get("listed") == "yes"
    if not can(subject, VIEW) or not can(subject, DELETE if listed else ADD):
        raise PermissionDenied
    person = scoped(subject, "people", Person.objects.all()).filter(pk=person_pk).first()
    if person is None:
        raise Http404
    if listed:
        service.opt_in(person)
        messages.success(request, _("The opt-out was removed."))
    else:
        service.opt_out(person, by_staff=True)
        if service.is_on():
            messages.success(request, _("This person is no longer listed in the member directory."))
        else:
            messages.success(request, _("This person will not be listed when the member directory is turned on."))
    return redirect("open_ams_people:member", person.pk)


def register() -> None:
    register_member_panel(
        MemberPanel("directory", gettext_lazy("Member directory"), "directory/staff/member_panel.html", panel, order=60)
    )
