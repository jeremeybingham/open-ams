# SPDX-License-Identifier: AGPL-3.0-or-later
"""Who may see a members-only page (#130), asked of the permission service (D-0106).

A signed-in person is admitted by a rule (``website.MembersOnly``) when, read through their own member scopes, they
hold a current membership (active or provisional) with this association of one of the rule's types, or serve today in
one of its groups; a rule with neither admits any current member. A page under several rules (its own and those of
pages above it) needs every one. Nobody is let past by a staff role: editors look at a page through the preview.
Visitors who are not signed in never get here: Wagtail's login restriction under each rule sends them to sign in.
"""

from django.http import HttpRequest, HttpResponse
from django.template.response import TemplateResponse
from django.urls import reverse
from django.utils.cache import add_never_cache_headers

from open_ams.permissions import member, scoped


def rules_for(restrictions):
    """The members-only rules standing on these view restrictions."""
    from open_ams.website.models import MembersOnly

    return MembersOnly.objects.filter(restriction__in=restrictions).prefetch_related("membership_types", "groups")


def admits(rule, user) -> bool:
    if user is None or not user.is_authenticated:
        return False
    from open_ams.groups.models import GroupMembership
    from open_ams.memberships.models import HOLDING
    from open_ams.people.federation import this_association

    subject = member(user)
    association = this_association()
    types = list(rule.membership_types.all())
    groups = list(rule.groups.all())
    if association is not None:
        current = scoped(subject, "memberships").filter(status__in=HOLDING, association=association)
        if not types and not groups and current.exists():
            return True
        if types and current.filter(type__in=types).exists():
            return True
    if groups:
        terms = scoped(subject, "group_memberships", GroupMembership.objects.current())
        if terms.filter(group__in=groups).exists():
            return True
    return False


def refused(page, request: HttpRequest) -> HttpResponse | None:
    """The friendly page for a signed-in person a rule over ``page`` does not admit, or None to serve the page."""
    restrictions = page.get_view_restrictions()
    if restrictions:
        request.website_private = True  # served or not, the answer is for this visitor only (views.serve)
    if not request.user.is_authenticated:
        return None  # Wagtail's login restriction sends them to sign in and back
    rules = [rule for rule in rules_for(restrictions) if not admits(rule, request.user)]
    if not rules:
        return None
    return refusal(request, page, rules)


def refusal(request: HttpRequest, page, rules) -> HttpResponse:
    """Why the person may not see the page: the types that would admit them and the groups they may know of."""
    types = sorted({t.label for rule in rules for t in rule.membership_types.all()})
    group_ids = {g.pk for rule in rules for g in rule.groups.all()}
    # Name only the groups the member may see (groups shown to members, and their own); hidden ones stay unnamed.
    groups = sorted(scoped(member(request.user), "groups").filter(pk__in=group_ids).values_list("name", flat=True))
    context = {
        "page": page,
        "types": types,
        "groups": groups,
        "other_groups": len(groups) < len(group_ids),
        "any_member": any(not rule.membership_types.all() and not rule.groups.all() for rule in rules),
        "join_url": reverse("memberships_portal:apply_list"),
        "portal_url": reverse("portal:home"),
    }
    response = TemplateResponse(request, "website/members_only.html", context, status=403)
    add_never_cache_headers(response)
    return response
