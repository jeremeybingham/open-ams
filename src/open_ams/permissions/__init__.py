# SPDX-License-Identifier: AGPL-3.0-or-later
"""The one permission service (D-0106, D-0101, D-0025): action permissions, roles, field policy, record scopes.

Every check of what someone may do, see or edit goes through here; no view, export or API endpoint checks fields or
records its own way. Each app declares its part in an ``access.py`` module, imported at start-up::

    from django.db.models import Q
    from django.utils.translation import gettext_lazy as _
    from open_ams.permissions import Actor, FieldRule, Scope, grant, register_rule, register_scope, sync_only

    register_rule(
        FieldRule("people", "email", see={Actor.STAFF, Actor.MEMBER, Actor.SYNC}, edit={Actor.STAFF, Actor.MEMBER}),
        sync_only("people", "nrds_id"),
    )
    register_scope(Scope("own_person", "people", _("My own record"), lambda s: Q(account=s.user),
                         actors=frozenset({Actor.MEMBER})))
    grant("membership", "people.view_person", "people.change_person")

Checks, given a subject (``staff(user)``, ``member(user)``, ``broker(user)``, ``api_client(...)``, ``visitor(user)``,
``directory_reader(user)``, ``SYNC_SUBJECT``):
``can(subject, "people.merge_person")``, ``can_see`` / ``can_edit`` / ``field_access(subject, "people", "email")``,
``visible_paths(...)`` and ``scoped(subject, "people")`` for the rows. Sensitive fields (D-0101) are off until the
module storing the association's choice registers a switch (``register_sensitive_switch``), and then need the
``permissions.view_sensitive`` permission. Starter roles (executive, membership, accounting, education, read-only)
are Django groups installed by ``migrate``.
"""

from open_ams.permissions.core import (
    DEFAULT_SEE,
    SENSITIVE_PERMISSION,
    SYNC_SUBJECT,
    Access,
    Actor,
    FieldRule,
    PermissionService,
    RuleError,
    Scope,
    StarterRole,
    Subject,
    api_client,
    broker,
    directory_reader,
    member,
    staff,
    sync_only,
    visitor,
)
from open_ams.reporting import catalogue

service = PermissionService(catalogue)
register_rule = service.register_rule
register_scope = service.register_scope
register_starter_role = service.register_starter_role
register_sensitive_switch = service.register_sensitive_switch
grant = service.grant
can = service.can
field_access = service.field_access
can_see = service.can_see
can_edit = service.can_edit
visible_paths = service.visible_paths
scoped = service.scoped

__all__ = [
    "DEFAULT_SEE",
    "SENSITIVE_PERMISSION",
    "SYNC_SUBJECT",
    "Access",
    "Actor",
    "FieldRule",
    "PermissionService",
    "RuleError",
    "Scope",
    "StarterRole",
    "Subject",
    "api_client",
    "broker",
    "can",
    "can_edit",
    "can_see",
    "directory_reader",
    "field_access",
    "grant",
    "member",
    "register_rule",
    "register_scope",
    "register_sensitive_switch",
    "register_starter_role",
    "scoped",
    "service",
    "staff",
    "sync_only",
    "visible_paths",
    "visitor",
]
