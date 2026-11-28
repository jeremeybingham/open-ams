# SPDX-License-Identifier: AGPL-3.0-or-later
"""Demo saved lists (D-0137, D-0170): two folders; a dynamic list of people who joined lately shared with all staff,
a list of lapsed memberships shared with the membership role, and a static list of gala invitations whose people were
tagged with a confirmed bulk action, so the run is recorded too.

Reads ``members`` from the people step.
"""

from django.contrib.auth.models import Group as Role

from open_ams.demo import Demo, register
from open_ams.lists import actions, service
from open_ams.lists.models import Folder, Kind, SavedList, Sharing, Tag
from open_ams.people.models import Person


def _where(*conditions: dict) -> dict:
    return {"version": 1, "filter": {"all": list(conditions)}}


@register(
    "lists",
    fills=[  # not lists.Folder: migrate makes the standard reports' folder (D-0174)
        "lists.SavedList", "lists.SavedListRow", "lists.Tag", "lists.PersonTag", "lists.BulkActionRun",
    ],
)  # fmt: skip
def build(demo: Demo) -> None:
    user = demo.staff.user
    events, renewals = Folder.objects.create(name="Events"), Folder.objects.create(name="Renewals")
    gala = Tag.objects.create(code="gala_2027", label="Gala 2027 invitation")
    Tag.objects.create(code="needs_call", label="Needs a call")

    SavedList.objects.create(
        name="Joined in the last 90 days", folder=renewals, source="people", owner=user, sharing=Sharing.STAFF,
        definition=_where(
            {"field": "memberships.joined_on", "op": "on", "value": {"relative": "last_days", "arg": 90}}
        ),
        columns=["member_number", "name", "memberships.type", "memberships.joined_on"],
    )  # fmt: skip
    lapsed = SavedList.objects.create(
        name="Lapsed memberships", folder=renewals, source="memberships", owner=user, sharing=Sharing.ROLES,
        definition=_where({"field": "status", "op": "eq", "value": "lapsed"}),
        columns=["person.member_number", "person.name", "type", "term_end"],
    )  # fmt: skip
    lapsed.roles.set(Role.objects.filter(role__starter="membership"))
    invitations = SavedList.objects.create(
        name="Gala 2027 invitations", folder=events, source="people", owner=user, kind=Kind.STATIC,
        definition=_where({"field": "tags.tag_code", "op": "eq", "value": gala.code}), columns=["name", "tags.tag"],
    )  # fmt: skip

    members = demo.made["members"]
    chosen = demo.rng.sample(members, k=max(1, min(len(members), len(members) // 10)))
    rows = Person.objects.filter(pk__in=[p.pk for p in chosen])
    actions.run(actions.get_action("add_tag"), rows, {"tag": gala}, by=user, subject=demo.staff)
    kept = service.take_snapshot(demo.staff, invitations)
    demo.count("saved lists", SavedList.objects.count())
    demo.count("people tagged", kept)
