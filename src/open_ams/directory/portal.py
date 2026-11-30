# SPDX-License-Identifier: AGPL-3.0-or-later
"""The directory in the portal (D-0193): its page for members with a current membership, the section on the profile
page that says whether the member is listed, and the member's own opt-out."""

from typing import Any

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy
from django.views.decorators.http import require_POST

from open_ams.directory import registry, service
from open_ams.directory.models import OptOut
from open_ams.people.models import Person
from open_ams.permissions import member, scoped


def _person(request: HttpRequest) -> Person | None:
    if not request.user.is_authenticated:
        return None
    return scoped(member(request.user), "people", Person.objects.all()).first()


def _holds_current(request: HttpRequest) -> bool:
    from open_ams.memberships.models import HOLDING
    from open_ams.people.federation import this_association

    association = this_association()
    if association is None or not request.user.is_authenticated:
        return False
    current = scoped(member(request.user), "memberships").filter(status__in=HOLDING, association=association)
    return current.exists()


def may_open(request: HttpRequest) -> bool:
    """The members' directory is for members with a current membership with this association, once it is on."""
    return service.is_on() and _holds_current(request)


def page_context(request: HttpRequest, *, public: bool) -> dict[str, Any]:
    """The search form, the page of people and the pager, for the portal page, the website page and the snippet."""
    shown = service.columns(public=public)
    paths = {column.path for column in shown}
    people = service.search(request.GET, public=public, shown=shown)
    page = Paginator(people, service.PER_PAGE).get_page(request.GET.get("page"))
    start = (page.number - 1) * service.PER_PAGE
    searches = [
        {"search": s, "value": request.GET.get(s.key, ""), "choices": s.choices() if s.choices else None}
        for s in registry.searches(public=public)
    ]
    kept = request.GET.copy()
    kept.pop("page", None)
    return {
        "columns": shown,
        "rows": service.rows(people, shown, slice(start, start + service.PER_PAGE)),
        "results_page": page,
        "q": request.GET.get("q", ""),
        "type": request.GET.get("type", ""),
        "types": service.type_choices() if "memberships.type" in paths else None,
        "searches": searches,
        "query": kept.urlencode(),
        "searched": any(request.GET.get(key) for key in ("q", "type", *(s.key for s in registry.searches()))),
    }


@login_required
def directory(request: HttpRequest) -> HttpResponse:
    if not may_open(request):
        raise Http404
    context = page_context(request, public=False)
    context["page_title"] = _("Member directory")
    person = _person(request)
    context["listing"] = listing(request, person) if person is not None else None
    return render(request, "directory/portal.html", context)


def listing(request: HttpRequest, person: Any) -> dict[str, Any] | None:
    """Whether the member is listed and what they may do about it; None when the directory does not concern them."""
    if not service.is_on():
        return None
    opted = OptOut.objects.filter(person=person).first()
    listed = service.is_listed(person)
    if not listed and opted is None:
        return None
    return {"listed": listed, "opted_out": opted is not None, "by_staff": bool(opted and opted.by_staff)}


@login_required
@require_POST
def change_listing(request: HttpRequest) -> HttpResponse:
    person = _person(request)
    if person is None or not service.is_on():
        raise Http404
    if request.POST.get("listed") == "no":
        service.opt_out(person, by_staff=False)
        messages.success(request, _("You are no longer listed in the member directory."))
    else:
        opted = OptOut.objects.filter(person=person).first()
        if opted is not None and opted.by_staff:
            messages.error(request, _("Staff took you out of the directory; ask them to list you again."))
        else:
            service.opt_in(person)
            messages.success(request, _("You are listed in the member directory again."))
    back = request.POST.get("next")
    return redirect("directory_portal:directory" if back == "directory" else "portal:profile")


def register() -> None:
    from open_ams.portal.registry import PortalPage, ProfileSection, register_page, register_profile_section

    register_page(
        PortalPage(
            "directory",
            gettext_lazy("Directory"),
            "directory_portal:directory",
            order=60,
            description=gettext_lazy("Find other members."),
            show=may_open,
        )
    )
    register_profile_section(ProfileSection("directory", "directory/profile_section.html", listing, order=50))
