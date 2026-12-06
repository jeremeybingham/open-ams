# SPDX-License-Identifier: AGPL-3.0-or-later
"""The memberships module's part of the permission service (D-0106): field rules, the member's own-records scopes
and the starter-role grants.

Members see their own memberships and terms (type, status, dates) and the moves of their memberships (from, to, the
day; not the reason or note); their own applications (type, when submitted and decided, not the check results or the
staff note) and their checklist steps (which step, done or not). Types, status labels and reasons are configuration:
the membership role may add and change them, only the executive role may delete one. The membership role moves
memberships, prepares batches and confirms them; status changes are never edited or deleted by
hand (the lifecycle service cancels a scheduled one).
"""

from dataclasses import replace

from django.db.models import Q
from django.utils.translation import gettext_lazy as _

from open_ams.permissions import Actor, FieldRule, Scope, Subject, grant, register_rule, register_scope

STAFF, MEMBER, SYNC, API = Actor.STAFF, Actor.MEMBER, Actor.SYNC, Actor.API_CLIENT
_SEEN_BY_MEMBER = frozenset({STAFF, MEMBER, SYNC})
_EDITED_BY_STAFF = frozenset({STAFF, SYNC})
_STAFF_AND_API = frozenset({STAFF, API, SYNC})
_API_WRITES = ("type", "status", "joined_on")


def _member_sees(source: str, *fields: str) -> list[FieldRule]:
    return [FieldRule(source, f, see=_SEEN_BY_MEMBER, edit=_EDITED_BY_STAFF) for f in fields]


register_rule(
    *_member_sees("membership_types", "code", "label", "description"),
    # API clients with memberships access read what the member sees, and when the record changed (D-0172). The member
    # directory may offer the type of a listed membership (D-0193).
    # API clients with write access add memberships (type, starting status, join date) and terms (#182, D-0200).
    *[
        replace(
            rule,
            see=rule.see | {API} | ({Actor.DIRECTORY} if rule.field == "type" else set()),
            edit=rule.edit | ({API} if rule.field in _API_WRITES else set()),
        )
        for rule in _member_sees(
            "memberships", "uuid", "type", "type_code", "status", "joined_on", "ended_on", "term_end"
        )
    ],
    *[FieldRule("memberships", f, see=frozenset({STAFF, API, SYNC})) for f in ("created_at", "updated_at")],
    *[
        replace(rule, see=rule.see | {API}, edit=rule.edit | {API})
        for rule in _member_sees("membership_terms", "start_date", "end_date")
    ],
    # How a term was granted and the staff note on it: not shown to the member.
    *[FieldRule("membership_terms", f, see=_STAFF_AND_API, edit=_STAFF_AND_API) for f in ("granted", "note")],
    *_member_sees("membership_status_changes", "from_status", "to_status", "effective_on", "state"),
    *_member_sees("membership_applications", "type", "type_code", "status", "submitted_at", "decided_at"),
    *_member_sees("membership_application_steps", "step", "done_at"),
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


def _own_applications(subject: Subject) -> Q:
    return Q(person__account=subject.user) if _signed_in(subject) else Q(pk__in=[])


def _own_application_steps(subject: Subject) -> Q:
    return Q(application__person__account=subject.user) if _signed_in(subject) else Q(pk__in=[])


def _current(subject: Subject) -> Q:
    from open_ams.memberships.models import Status
    from open_ams.people.federation import this_association

    association = this_association()
    if association is None:
        return Q(pk__in=[])
    return Q(status__in=(Status.ACTIVE, Status.PROVISIONAL), association=association)


def _current_members(subject: Subject) -> Q:
    from open_ams.memberships.models import Membership

    return Q(pk__in=Membership.objects.filter(_current(subject)).values("person"))


_MEMBER = frozenset({MEMBER})
register_scope(
    # For API clients (D-0172): a token limited to this association's current members and their memberships.
    Scope(
        "current_members", "people", _("Current members of this association"), _current_members, actors=frozenset({API})
    ),
    Scope(
        "current_memberships",
        "memberships",
        _("Current memberships with this association"),
        _current,
        actors=frozenset({API}),
    ),
    Scope("own_memberships", "memberships", _("My memberships"), _own_memberships, actors=_MEMBER),
    Scope("own_membership_terms", "membership_terms", _("My membership terms"), _own_terms, actors=_MEMBER),
    Scope(
        "own_membership_status_changes",
        "membership_status_changes",
        _("My membership status changes"),
        _own_changes,
        actors=_MEMBER,
    ),
    Scope("own_applications", "membership_applications", _("My applications"), _own_applications, actors=_MEMBER),
    Scope(
        "own_application_steps",
        "membership_application_steps",
        _("My application steps"),
        _own_application_steps,
        actors=_MEMBER,
    ),
)

_RECORDS = ("membership", "membershipterm")
_TYPES = (
    "membershiptype",
    "eligibilityrule",
    "statuslabel",
    "statusreason",
    "checkliststep",
    "typecheckliststep",
    "applicationquestion",
)
_APPLICATIONS = ("application", "applicationstep")
_LIFECYCLE = ("statuschange", "membershipbatch", "membershipbatchitem")


def _perms(actions: tuple[str, ...], models: tuple[str, ...]) -> list[str]:
    return [f"memberships.{action}_{model}" for action in actions for model in models]


_ALL = ("view", "add", "change", "delete")
_MOVES = ("memberships.move_membership", "memberships.confirm_membershipbatch", "memberships.decide_application")
# Applications are made in the portal and changed only by the service: staff view them, tick steps (change) and decide;
# adding one starts it for a person or submits it on their behalf (#183).
_APPLICATION_STAFF = [*_perms(("view", "change"), _APPLICATIONS), "memberships.add_application"]
grant(
    "executive",
    *_perms(_ALL, _RECORDS + _TYPES),
    *_perms(("view", "add"), _LIFECYCLE),
    *_APPLICATION_STAFF,
    *_MOVES,
)
grant(
    "membership",
    *_perms(_ALL, _RECORDS),
    *_perms(("view", "add", "change"), _TYPES),
    *_perms(("view", "add"), _LIFECYCLE),
    *_APPLICATION_STAFF,
    *_MOVES,
)
for role in ("accounting", "education", "read_only"):
    grant(role, *_perms(("view",), _RECORDS + _TYPES + _LIFECYCLE + _APPLICATIONS))
