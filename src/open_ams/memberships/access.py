# SPDX-License-Identifier: AGPL-3.0-or-later
"""The memberships module's part of the permission service (D-0106): field rules, the member's own-records scopes
and the starter-role grants.

Members see their own memberships and terms (type, status, dates) and the moves of their memberships (from, to, the
day; not the reason or note). Types, status labels and reasons are configuration: the membership role may add and
change them, only the executive role may delete one. The membership role moves memberships, prepares batches and
confirms them; status changes are never edited or deleted by hand (the lifecycle service cancels a scheduled one).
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
    *_member_sees("membership_types", "code", "label", "description"),
    *_member_sees("memberships", "uuid", "type", "type_code", "status", "joined_on", "ended_on", "term_end"),
    *_member_sees("membership_terms", "start_date", "end_date"),
    *_member_sees("membership_status_changes", "from_status", "to_status", "effective_on", "state"),
)


def _signed_in(subject: Subject) -> bool:
    user = subject.user
    return user is not None and user.is_authenticated and user.pk is not None


def _own_memberships(subject: Subject) -> Q:
    return Q(person__account=subject.user) if _signed_in(subject) else Q(pk__in=[])


def _own_changes(subject: Subject) -> Q:
    return Q(membership__person__account=subject.user) if _signed_in(subject) else Q(pk__in=[])


def _own_terms(subject: Subject) -> Q:
    return Q(membership__person__account=subject.user) if _signed_in(subject) else Q(pk__in=[])


_MEMBER = frozenset({MEMBER})
register_scope(
    Scope("own_memberships", "memberships", _("My memberships"), _own_memberships, actors=_MEMBER),
    Scope("own_membership_terms", "membership_terms", _("My membership terms"), _own_terms, actors=_MEMBER),
    Scope(
        "own_membership_status_changes",
        "membership_status_changes",
        _("My membership status changes"),
        _own_changes,
        actors=_MEMBER,
    ),
)

_RECORDS = ("membership", "membershipterm")
_TYPES = ("membershiptype", "eligibilityrule", "statuslabel", "statusreason")
_LIFECYCLE = ("statuschange", "membershipbatch", "membershipbatchitem")


def _perms(actions: tuple[str, ...], models: tuple[str, ...]) -> list[str]:
    return [f"memberships.{action}_{model}" for action in actions for model in models]


_ALL = ("view", "add", "change", "delete")
_MOVES = ("memberships.move_membership", "memberships.confirm_membershipbatch")
grant("executive", *_perms(_ALL, _RECORDS + _TYPES), *_perms(("view", "add"), _LIFECYCLE), *_MOVES)
grant(
    "membership",
    *_perms(_ALL, _RECORDS),
    *_perms(("view", "add", "change"), _TYPES),
    *_perms(("view", "add"), _LIFECYCLE),
    *_MOVES,
)
for role in ("accounting", "education", "read_only"):
    grant(role, *_perms(("view",), _RECORDS + _TYPES + _LIFECYCLE))
