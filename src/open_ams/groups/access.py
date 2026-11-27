# SPDX-License-Identifier: AGPL-3.0-or-later
"""The groups module's part of the permission service (D-0106, D-0134): field rules, member scopes and the
starter-role grants.

Members see the groups whose visibility is "members" or "public" and the groups they serve in, and their own terms.
They do not see other members' terms (rosters) yet: who may see a roster is for the portal (#25) to settle.
"""

from django.db.models import Q
from django.utils.translation import gettext_lazy as _

from open_ams.permissions import Actor, FieldRule, Scope, Subject, grant, register_rule, register_scope

STAFF, MEMBER, SYNC = Actor.STAFF, Actor.MEMBER, Actor.SYNC
_SEEN_BY_MEMBER = frozenset({STAFF, MEMBER, SYNC})
_EDITED_BY_STAFF = frozenset({STAFF, SYNC})


def _member_sees(source: str, *fields: str) -> list[FieldRule]:
    return [FieldRule(source, f, see=_SEEN_BY_MEMBER, edit=_EDITED_BY_STAFF) for f in fields]


register_rule(
    *_member_sees("groups", "uuid", "name", "type", "type_code", "description", "start_date", "end_date"),
    *_member_sees("group_memberships", "position", "position_code", "start_date", "end_date"),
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


_MEMBER = frozenset({MEMBER})
register_scope(
    Scope("member_groups", "groups", _("Groups shown to members and my groups"), _visible_groups, actors=_MEMBER),
    Scope("own_group_memberships", "group_memberships", _("My group memberships"), _own_terms, actors=_MEMBER),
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
