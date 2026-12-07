# SPDX-License-Identifier: AGPL-3.0-or-later
"""The people module's part of the permission service (D-0106): field rules, the member's own-record scopes and the
starter-role grants.

Fields with no rule here are seen and edited by staff and the sync only. Brokers get no rules or scopes from the
core: which roles make someone a broker is a layer's business (the REALTOR® layer, D-0075).
"""

from dataclasses import replace

from django.db.models import Q
from django.utils.translation import gettext_lazy as _

from open_ams.permissions import Actor, FieldRule, Scope, Subject, grant, register_rule, register_scope

STAFF, MEMBER, SYNC, API, VISITOR = Actor.STAFF, Actor.MEMBER, Actor.SYNC, Actor.API_CLIENT, Actor.VISITOR
DIRECTORY = Actor.DIRECTORY
_SEEN_BY_MEMBER = frozenset({STAFF, MEMBER, SYNC})


def _member_sees(source: str, *fields: str) -> list[FieldRule]:
    return [FieldRule(source, f, see=_SEEN_BY_MEMBER, edit=frozenset({STAFF, SYNC})) for f in fields]


def _member_edits(source: str, *fields: str) -> list[FieldRule]:
    return [FieldRule(source, f, see=_SEEN_BY_MEMBER, edit=_SEEN_BY_MEMBER) for f in fields]


_CONTACT = ("type", "type_code", "is_preferred")


def _api_reads(rules: list[FieldRule], *fields: str) -> list[FieldRule]:
    """The same rules, with API clients seeing ``fields`` (all when none are named). API clients see only fields
    whose rule names them (D-0107, D-0172); their token's access gives the permissions."""
    return [replace(r, see=r.see | {API}) if not fields or r.field in fields else r for r in rules]


def _api_writes(rules: list[FieldRule], *fields: str) -> list[FieldRule]:
    """The same rules, with API clients seeing and editing ``fields`` (all when none are named; #181, D-0198). A token
    with write access holds the change permissions; a sensitive field stays out of reach (no token holds
    ``permissions.view_sensitive``)."""
    return [replace(r, see=r.see | {API}, edit=r.edit | {API}) if not fields or r.field in fields else r for r in rules]


_PERSON_NAMES = ("member_number", "prefix", "given_name", "middle_name", "family_name", "suffix")
_ADDRESS = ("line1", "line2", "line3", "locality", "region", "postal_code", "country", "no_mail")


def _contact(source: str, *fields: str) -> list[FieldRule]:
    """A kind of contact point: the member keeps their own up to date; API clients read and write it; its UUID is
    read by staff and API clients (they name a row by it to change or remove it)."""
    return [
        *_api_writes(_member_edits(source, *fields, *_CONTACT)),
        FieldRule(source, "uuid", see=frozenset({STAFF, API, SYNC})),
    ]


_RULES = (
    # The member sees their own record; they keep their preferred name, birth date and contact points up to date.
    # Legal names and the member number are changed by staff (or the sync), who can check them.
    # API clients with people access read the person, their contact points and an organization's UUID, name and kind;
    # with write access they change what they read (#181).
    *_api_writes(_api_reads(_member_sees("people", "uuid", *_PERSON_NAMES)), *_PERSON_NAMES),
    # Website visitors see a person's display name, and only where a visitor scope gives them rows that lead to it
    # (the terms of public groups, D-0186); there is no visitor scope on people itself.
    *[replace(r, see=r.see | {VISITOR}) for r in _api_reads(_member_sees("people", "name"))],
    *_api_writes(_member_edits("people", "preferred_name", "birth_date")),  # birth date: sensitive, never to a token
    *[FieldRule("people", f, see=frozenset({STAFF, API, SYNC})) for f in ("created_at", "updated_at")],
    *_member_sees("relationships", "role", "role_code", "start_date", "end_date", "is_primary"),
    *_api_writes(
        _api_reads(_member_sees("organizations", "uuid", "name", "kind", "website")), "name", "kind", "website"
    ),
    *[FieldRule("organizations", f, see=frozenset({STAFF, API, SYNC})) for f in ("created_at", "updated_at")],
    *_contact("email_addresses", "email"),
    *_contact("phones", "number", "extension", "no_calls", "no_texts"),
    *_contact("addresses", *_ADDRESS),
)

# What the member directory may offer (D-0193): staff pick among these, and the directory's scopes give the rows
# (listed members, their preferred contact points, their current relationships). Street lines, birth dates and
# member numbers are never offered.
_DIRECTORY_OFFERS = {
    "people": ("name", "prefix", "given_name", "family_name", "suffix", "preferred_name"),
    "email_addresses": ("email",),
    "phones": ("number", "extension"),
    "addresses": ("locality", "region", "postal_code", "country"),
    "relationships": ("role",),
    "organizations": ("name",),
}
register_rule(
    *[replace(r, see=r.see | {DIRECTORY}) if r.field in _DIRECTORY_OFFERS.get(r.source, ()) else r for r in _RULES]
)


def _signed_in(subject: Subject) -> bool:
    # Without this guard ``Q(account=None)`` would match every person who has no login.
    user = subject.user
    return user is not None and user.is_authenticated and user.pk is not None


def _own(lookup: str):
    def condition(subject: Subject) -> Q:
        return Q(**{lookup: subject.user}) if _signed_in(subject) else Q(pk__in=[])

    return condition


def _own_organizations(subject: Subject) -> Q:
    from open_ams.people.models import Relationship

    if not _signed_in(subject):
        return Q(pk__in=[])
    return Q(pk__in=Relationship.objects.filter(person__account=subject.user).values("organization"))


_MEMBER = frozenset({MEMBER})
register_scope(
    Scope("own_person", "people", _("My own record"), _own("account"), actors=_MEMBER),
    Scope("own_relationships", "relationships", _("My relationships"), _own("person__account"), actors=_MEMBER),
    Scope("own_organizations", "organizations", _("Organizations I belong to"), _own_organizations, actors=_MEMBER),
    Scope(
        "own_email_addresses",
        "email_addresses",
        _("My email addresses"),
        _own("person__account"),
        actors=_MEMBER,
    ),
    Scope("own_phones", "phones", _("My phones"), _own("person__account"), actors=_MEMBER),
    Scope("own_addresses", "addresses", _("My addresses"), _own("person__account"), actors=_MEMBER),
)

_RECORDS = ("person", "organization", "relationship", "emailaddress", "phone", "address")
_CODE_LISTS = ("relationshiprole", "contacttype")


def _perms(actions: tuple[str, ...], models: tuple[str, ...]) -> list[str]:
    return [f"people.{action}_{model}" for action in actions for model in models]


# Duplicates (D-0030, D-0135): pairs are viewed and dismissed (change); merge records are only viewed.
_MERGE_VIEW = ("people.view_duplicatepair", "people.view_personmerge")
_MERGING = ("people.merge_person", "people.change_duplicatepair", *_MERGE_VIEW)

# Portal logins (#183): invite a person, disable and enable a member's login. The accounts app loads before the starter
# roles exist, so its two permissions are granted here with the people they act on.
_LOGINS = ("accounts.add_invitation", "accounts.manage_login")

_ALL = ("view", "add", "change", "delete")
grant("executive", *_perms(_ALL, _RECORDS + _CODE_LISTS), *_MERGING, *_LOGINS)
grant("membership", *_perms(_ALL, _RECORDS), *_perms(("view", "change"), _CODE_LISTS), *_MERGING, *_LOGINS)
for role in ("accounting", "education", "read_only"):
    grant(role, *_perms(("view",), _RECORDS + _CODE_LISTS), *_MERGE_VIEW)
