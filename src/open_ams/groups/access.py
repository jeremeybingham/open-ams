# SPDX-License-Identifier: AGPL-3.0-or-later
"""The groups module's part of the permission service (D-0106, D-0134): field rules, member scopes and the
starter-role grants.

Members see the groups whose visibility is "members" or "public" and the groups they serve in, and their own terms.
They do not see other members' terms (rosters) yet: who may see a roster is for the portal (#25) to settle.
Website visitors (D-0186) see public groups that are not dissolved and their current terms: the group's name, type
and description, and each term's position and the person's display name (the people block on website pages).
"""

from django.db.models import Q
from django.utils.translation import gettext_lazy as _

from open_ams.permissions import Actor, FieldRule, Scope, Subject, grant, register_rule, register_scope

STAFF, MEMBER, SYNC, VISITOR = Actor.STAFF, Actor.MEMBER, Actor.SYNC, Actor.VISITOR
_SEEN_BY_MEMBER = frozenset({STAFF, MEMBER, SYNC})
_SEEN_BY_VISITOR = _SEEN_BY_MEMBER | {VISITOR}
_EDITED_BY_STAFF = frozenset({STAFF, SYNC})


API = Actor.API_CLIENT
_MEMBER_AND_API = _SEEN_BY_MEMBER | {API}
_VISITOR_AND_API = _SEEN_BY_VISITOR | {API}
_STAFF_AND_API = frozenset({STAFF, API, SYNC})
_EDITED_BY_API = _EDITED_BY_STAFF | {API}


def _rules(source: str, see: frozenset[Actor], edit: frozenset[Actor], *fields: str) -> list[FieldRule]:
    return [FieldRule(source, f, see=see, edit=edit) for f in fields]


# Same visibility as before for members and visitors; API clients (D-0172) read the fields and, with write access,
# change those staff change by hand: not the UUID, the type's code or the record's dates (#186, D-0204).
register_rule(
    *_rules("groups", _VISITOR_AND_API, _EDITED_BY_STAFF, "uuid", "type_code"),
    *_rules("groups", _VISITOR_AND_API, _EDITED_BY_API, "name", "type", "description"),
    *_rules("groups", _MEMBER_AND_API, _EDITED_BY_API, "start_date", "end_date"),
    *_rules("groups", _STAFF_AND_API, _STAFF_AND_API, "visibility"),
    *_rules("groups", _STAFF_AND_API, _STAFF_AND_API - {API}, "created_at", "updated_at"),
    *_rules("group_memberships", _VISITOR_AND_API, _EDITED_BY_STAFF, "position_code"),
    *_rules("group_memberships", _VISITOR_AND_API, _EDITED_BY_API, "position"),
    *_rules("group_memberships", _MEMBER_AND_API, _EDITED_BY_API, "start_date", "end_date"),
)


def _signed_in(subject: Subject) -> bool:
    user = subject.user
    return user is not None and user.is_authenticated and user.pk is not None


def _visible_groups(subject: Subject) -> Q:
    from open_ams.groups.models import Group

    visible = Q(visibility__in=[Group.Visibility.MEMBERS, Group.Visibility.PUBLIC])
    if not _signed_in(subject):
        return Q(pk__in=[])
    return visible | Q(memberships__person__account=subject.user)


def _own_terms(subject: Subject) -> Q:
    return Q(person__account=subject.user) if _signed_in(subject) else Q(pk__in=[])


def _public_groups(subject: Subject) -> Q:
    from open_ams.groups.models import Group, association_today

    return Q(visibility=Group.Visibility.PUBLIC) & (Q(end_date__isnull=True) | Q(end_date__gte=association_today()))


def _public_terms(subject: Subject) -> Q:
    from open_ams.groups.models import Group, _in_force, association_today

    today = association_today()
    in_force = Q(group__end_date__isnull=True) | Q(group__end_date__gte=today)
    return Q(group__visibility=Group.Visibility.PUBLIC) & in_force & _in_force(today)


_MEMBER = frozenset({MEMBER})
_VISITOR = frozenset({VISITOR})
register_scope(
    Scope("member_groups", "groups", _("Groups shown to members and my groups"), _visible_groups, actors=_MEMBER),
    Scope("own_group_memberships", "group_memberships", _("My group memberships"), _own_terms, actors=_MEMBER),
    Scope("public_groups", "groups", _("Public groups"), _public_groups, actors=_VISITOR),
    Scope(
        "public_group_terms", "group_memberships", _("Current terms in public groups"), _public_terms, actors=_VISITOR
    ),
)

_RECORDS = ("group", "groupmembership")
_CODE_LISTS = ("grouptype", "position")


def _perms(actions: tuple[str, ...], models: tuple[str, ...]) -> list[str]:
    return [f"groups.{action}_{model}" for action in actions for model in models]


_ALL = ("view", "add", "change", "delete")
grant("executive", *_perms(_ALL, _RECORDS + _CODE_LISTS))
grant("membership", *_perms(_ALL, _RECORDS), *_perms(("view", "change"), _CODE_LISTS))
for role in ("accounting", "education", "read_only"):
    grant(role, *_perms(("view",), _RECORDS + _CODE_LISTS))
