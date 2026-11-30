# SPDX-License-Identifier: AGPL-3.0-or-later
"""The permission service: who may do what, see or edit which fields, and see which records (D-0106, D-0101).

Three levels:

- **Action permissions** are Django permissions (``"app_label.codename"``), declared by each module on its models
  (``Meta.permissions``). Staff roles are Django groups that bundle them; the starter roles are registered here and
  installed as data by ``migrate`` (``roles.py``).
- **The field policy** sits on catalogue fields (``open_ams.reporting``): a ``FieldRule`` says which actors see a
  field and which edit it. A field with no rule is seen and edited by staff (with the permissions the catalogue
  names) and by the sync, and by nobody else.
- **Record scopes** are registered query filters on a catalogue source, applied in the database.

Everything goes through a ``PermissionService``; the application uses the one in ``open_ams.permissions``.
"""

from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from enum import IntEnum, StrEnum
from typing import Any

from django.db import models
from django.db.models import Q
from django.utils.functional import Promise

from open_ams.reporting import Catalogue, ResolvedField

SENSITIVE_PERMISSION = "permissions.view_sensitive"


class RuleError(Exception):
    """A registration that does not fit."""


class Actor(StrEnum):
    """Who is acting. Field rules and scopes are written per actor (D-0106)."""

    STAFF = "staff"  # a staff user, with the permissions of their roles
    MEMBER = "member"  # a person looking at their own record in the portal
    BROKER = "broker"  # someone looking at the people of their organization (D-0075)
    API_CLIENT = "api_client"  # a named API client (D-0107), never a staff user
    SYNC = "sync"  # a sync process, such as the M1 sync (D-0084)
    VISITOR = "visitor"  # anyone reading the public website, signed in or not (D-0186)
    DIRECTORY = "directory"  # anyone reading the member directory: members, the public, API clients (D-0193)


class Access(IntEnum):
    """What an actor may do with a field, from least to most."""

    NONE = 0
    VIEW = 1
    EDIT = 2


@dataclass(frozen=True)
class Subject:
    """The actor a check is made for.

    Build one with ``staff(user)``, ``member(user)``, ``broker(user)``, ``api_client(...)`` or ``SYNC_SUBJECT``.
    ``permissions`` holds what an actor without a user account has been granted (an API client's token scopes).
    ``scopes`` names the record scopes an API client is limited to; ``None`` means no limit.
    """

    actor: Actor
    user: Any = None
    permissions: frozenset[str] = frozenset()
    scopes: tuple[str, ...] | None = None
    client: Any = None

    def has_perm(self, permission: str) -> bool:
        if not permission:
            return True
        if self.actor is Actor.SYNC:
            return True  # the sync is our own code; the field policy decides what it may change
        if self.actor in (Actor.VISITOR, Actor.DIRECTORY):
            return False  # a website or directory reader holds no permissions, even when staff are signed in
        if self.user is not None:
            return bool(self.user.has_perm(permission))
        return permission in self.permissions


def staff(user: Any) -> Subject:
    return Subject(Actor.STAFF, user=user)


def member(user: Any) -> Subject:
    return Subject(Actor.MEMBER, user=user)


def broker(user: Any) -> Subject:
    return Subject(Actor.BROKER, user=user)


def api_client(client: Any, *, permissions: Iterable[str] = (), scopes: Iterable[str] | None = None) -> Subject:
    return Subject(
        Actor.API_CLIENT,
        client=client,
        permissions=frozenset(permissions),
        scopes=tuple(scopes) if scopes is not None else None,
    )


def visitor(user: Any = None) -> Subject:
    """A website visitor: what the public website shows anyone, whoever is signed in (D-0186)."""
    return Subject(Actor.VISITOR, user=user)


def directory_reader(user: Any = None) -> Subject:
    """Someone reading the member directory (D-0193): what any reader of it may see, whoever they are. The
    directory's settings narrow the fields further (public ones only for readers who are not members)."""
    return Subject(Actor.DIRECTORY, user=user)


SYNC_SUBJECT = Subject(Actor.SYNC)

# Actors whose field and action rights come from permissions, not only from the field rule.
_PERMISSION_ACTORS = frozenset({Actor.STAFF, Actor.API_CLIENT})
# Actors that see a sensitive field without the sensitive-data permission: the member sees their own data (D-0101)
# and the sync moves it. Everybody else needs the permission.
_SENSITIVE_WITHOUT_PERMISSION = frozenset({Actor.MEMBER, Actor.SYNC})

DEFAULT_SEE = frozenset({Actor.STAFF, Actor.SYNC})
DEFAULT_EDIT = frozenset({Actor.STAFF, Actor.SYNC})


@dataclass(frozen=True)
class FieldRule:
    """Who sees and who edits one catalogue field: ``FieldRule("people", "email", see=..., edit=...)``.

    ``see`` and ``edit`` are sets of actors; every actor in ``edit`` must be in ``see``. ``edit`` defaults to the
    actors of ``see`` that edit a field with no rule (staff and the sync). A field edited only by the sync
    has ``edit={Actor.SYNC}`` (``sync_only()`` builds it). For staff and API clients the permissions still apply: to
    see, those the catalogue names on the path (or ``see_permission``); to edit, ``edit_permission``, by default the
    Django change permission of the source's model. A layer registers rules on the fields it adds, and may replace a
    core rule with ``replace=True`` (the M1 access codes, D-0084).
    """

    source: str
    field: str
    see: frozenset[Actor] = DEFAULT_SEE
    edit: frozenset[Actor] | None = None
    see_permission: str = ""
    edit_permission: str = ""
    replace: bool = False

    def __post_init__(self) -> None:
        see = frozenset(Actor(a) for a in self.see)
        edit = DEFAULT_EDIT & see if self.edit is None else frozenset(Actor(a) for a in self.edit)
        if not edit <= see:
            raise RuleError(f"Field {self.source}.{self.field}: an actor that edits must also see it")
        object.__setattr__(self, "see", see)
        object.__setattr__(self, "edit", edit)


def sync_only(source: str, field: str, *, see: Iterable[Actor] = DEFAULT_SEE, replace: bool = False) -> FieldRule:
    """A field only the sync changes; ``see`` says who sees it."""
    return FieldRule(source, field, see=frozenset(see), edit=frozenset({Actor.SYNC}), replace=replace)


@dataclass(frozen=True)
class Scope:
    """A record scope: a query filter on one catalogue source.

    ``filter`` gets the subject and returns a ``Q`` on the source's model, for example
    ``lambda s: Q(account=s.user)``. ``actors`` lists the actors it applies to on its own (members get "my own
    record"); staff roles pick scopes by key (``Role.scopes``), API clients through their token, from the scopes that
    list ``Actor.API_CLIENT`` (D-0172).
    """

    key: str
    source: str
    label: str | Promise
    filter: Callable[[Subject], Q]
    actors: frozenset[Actor] = frozenset()


@dataclass(frozen=True)
class StarterRole:
    """A staff role shipped as data (D-0106). Modules and layers add permissions with ``grant()``."""

    key: str
    label: str | Promise
    description: str | Promise = ""


@dataclass
class PermissionService:
    """The registries and the checks. The application uses the one in ``open_ams.permissions``; tests build their
    own over their own catalogue."""

    catalogue: Catalogue
    rules: dict[tuple[str, str], FieldRule] = field(default_factory=dict)
    scopes: dict[str, Scope] = field(default_factory=dict)
    starter_roles: dict[str, StarterRole] = field(default_factory=dict)
    grants: dict[str, set[str]] = field(default_factory=dict)
    sensitive_switches: list[Callable[[ResolvedField], bool]] = field(default_factory=list)

    # --- registration (each app's access.py) ---

    def register_rule(self, *rules: FieldRule) -> None:
        for rule in rules:
            key = (rule.source, rule.field)
            if key in self.rules and not rule.replace:
                raise RuleError(f"Field {rule.source}.{rule.field} has a rule already; pass replace=True")
            self.rules[key] = rule

    def register_scope(self, *scopes: Scope) -> None:
        for scope in scopes:
            if scope.key in self.scopes:
                raise RuleError(f"Scope {scope.key!r} is registered twice")
            self.scopes[scope.key] = scope

    def register_starter_role(self, *roles: StarterRole) -> None:
        for role in roles:
            if role.key in self.starter_roles:
                raise RuleError(f"Starter role {role.key!r} is registered twice")
            self.starter_roles[role.key] = role
            self.grants.setdefault(role.key, set())

    def grant(self, role_key: str, *permissions: str) -> None:
        """Add permissions to a starter role; installed on the next ``migrate`` (``roles.py``)."""
        if role_key not in self.starter_roles:
            raise RuleError(f"No starter role {role_key!r}")
        self.grants[role_key].update(permissions)

    def register_sensitive_switch(self, switch: Callable[[ResolvedField], bool]) -> None:
        """Tell whether the association has turned a sensitive field on (D-0101). The module that stores the
        setting registers it. With no switch, or when any switch says no, sensitive fields are off for everyone."""
        self.sensitive_switches.append(switch)

    # --- actions ---

    def can(self, subject: Subject, permission: str) -> bool:
        """Whether the subject may do an action, such as ``"people.merge_person"``."""
        if subject.actor not in _PERMISSION_ACTORS and subject.actor is not Actor.SYNC:
            # Members and brokers act on their own records through views that check scopes and the field policy;
            # they hold no staff action permissions even if their account was given some.
            return False
        return subject.has_perm(permission)

    # --- fields ---

    def rule_for(self, resolved: ResolvedField) -> FieldRule:
        owner = resolved.sources[-1].key
        return self.rules.get((owner, resolved.field.key)) or FieldRule(owner, resolved.field.key)

    def sensitive_on(self, resolved: ResolvedField) -> bool:
        return bool(self.sensitive_switches) and all(switch(resolved) for switch in self.sensitive_switches)

    def field_access(self, subject: Subject, source_key: str, path: str) -> Access:
        """What the subject may do with a field path from a source: ``Access.NONE``, ``VIEW`` or ``EDIT``."""
        resolved = self.catalogue.resolve(source_key, path)
        rule = self.rule_for(resolved)
        if resolved.sensitive:
            if not self.sensitive_on(resolved):
                return Access.NONE
            if subject.actor not in _SENSITIVE_WITHOUT_PERMISSION and not subject.has_perm(SENSITIVE_PERMISSION):
                return Access.NONE
        return self.rule_access(
            subject,
            rule,
            permissions=resolved.permissions,
            change_permission=_change_permission(resolved),
            # Fields reached through a relation are edited on their own record, not from here.
            view_only=resolved.field.computed or bool(resolved.relations),
        )

    def rule_access(
        self,
        subject: Subject,
        rule: FieldRule,
        *,
        permissions: Iterable[str] = (),
        change_permission: str = "",
        view_only: bool = False,
    ) -> Access:
        """What the subject may do with a field under ``rule``: the field policy without the catalogue.

        ``field_access`` uses it for catalogue fields; fields defined as data (custom fields, D-0026) use it with the
        rule their definition gives. ``permissions`` are needed to see (unless the rule names ``see_permission``),
        ``change_permission`` to edit (unless the rule names ``edit_permission``); both apply to staff and API clients.
        """
        actor = subject.actor
        if actor not in rule.see:
            return Access.NONE
        if actor in _PERMISSION_ACTORS:
            needed = {rule.see_permission} if rule.see_permission else set(permissions)
            if not all(subject.has_perm(p) for p in needed):
                return Access.NONE
        if actor not in rule.edit or view_only:
            return Access.VIEW
        if actor in _PERMISSION_ACTORS and not subject.has_perm(rule.edit_permission or change_permission):
            return Access.VIEW
        return Access.EDIT

    def can_see(self, subject: Subject, source_key: str, path: str) -> bool:
        return self.field_access(subject, source_key, path) >= Access.VIEW

    def can_edit(self, subject: Subject, source_key: str, path: str) -> bool:
        return self.field_access(subject, source_key, path) >= Access.EDIT

    def visible_paths(self, subject: Subject, source_key: str, paths: Iterable[str]) -> list[str]:
        """The paths, in order, that the subject may see: what lists, reports, exports and the API show."""
        return [path for path in paths if self.can_see(subject, source_key, path)]

    # --- records ---

    def scoped(self, subject: Subject, source_key: str, queryset: models.QuerySet | None = None) -> models.QuerySet:
        """The source's rows the subject may see, filtered in the database.

        Staff: every row, unless each of their roles carries scopes on this source; then the rows any of those scopes
        allow. A role naming a scope that is no longer registered allows no rows. Members and brokers: the rows the
        scopes registered for their actor allow, and none if there is no such scope. API clients: like a role, the
        rows any of their token's scopes on this source allow, or every row when none is on it (an empty tuple: none;
        a scope no longer registered: none). Website visitors and directory readers: like members, the rows their
        actor's scopes allow.
        The sync: every row.
        """
        source = self.catalogue.source(source_key)
        queryset = source.get_queryset() if queryset is None else queryset
        condition = self._condition(subject, source_key)
        return queryset if condition is None else queryset.filter(condition)

    def _condition(self, subject: Subject, source_key: str) -> Q | None:
        nothing = Q(pk__in=[])
        actor = subject.actor
        if actor is Actor.SYNC:
            return None
        if actor is Actor.API_CLIENT:
            if subject.scopes is None:
                return None
            if any(key not in self.scopes for key in subject.scopes):
                return nothing
            relevant = [key for key in subject.scopes if self.scopes[key].source == source_key]
            if not relevant:
                return None if subject.scopes else nothing  # like a role: scopes limit only their own sources
            return self._either(subject, relevant, source_key) or nothing
        if actor in (Actor.MEMBER, Actor.BROKER, Actor.VISITOR, Actor.DIRECTORY):
            keys = [s.key for s in self.scopes.values() if s.source == source_key and actor in s.actors]
            return self._either(subject, keys, source_key) or nothing
        user = subject.user
        if user is None or not user.is_active:
            return nothing
        if user.is_superuser:
            return None
        from open_ams.permissions.models import Role

        groups = list(user.groups.all())
        if not groups:
            return None  # no roles, so no permissions beyond those given directly; actions gate the rest
        scopes_by_group = dict(Role.objects.filter(group__in=groups).values_list("group_id", "scopes"))
        combined: Q | None = None
        for group in groups:
            keys = scopes_by_group.get(group.pk) or []
            if any(key not in self.scopes for key in keys):
                condition = nothing
            else:
                relevant = [key for key in keys if self.scopes[key].source == source_key]
                if not relevant:
                    return None  # this role sees every row of the source
                condition = self._either(subject, relevant, source_key) or nothing
            combined = condition if combined is None else combined | condition
        return combined

    def _either(self, subject: Subject, keys: Iterable[str], source_key: str) -> Q | None:
        combined: Q | None = None
        for key in keys:
            scope = self.scopes.get(key)
            if scope is None or scope.source != source_key:
                continue
            condition = scope.filter(subject)
            combined = condition if combined is None else combined | condition
        return combined


def _change_permission(resolved: ResolvedField) -> str:
    opts = resolved.sources[-1].get_model()._meta
    return f"{opts.app_label}.change_{opts.model_name}"
