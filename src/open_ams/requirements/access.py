# SPDX-License-Identifier: AGPL-3.0-or-later
"""The requirements module's part of the permission service (D-0106, D-0165): field rules, the member's own-records
scope and the starter-role grants.

Members see their own credentials (type, number, region, issuer, dates, status), not how they were last checked.
Credential types are configuration: the membership role may add and change them, only the executive role may delete
one. The membership and education roles keep credentials (education staff record designations); accounting and
read-only staff see them.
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
    *_member_sees("credential_types", "code", "label", "kind", "description"),
    *_member_sees(
        "credentials",
        "uuid", "type", "type_code", "kind", "issuer", "issuer_name", "number", "region", "issued_on", "expires_on",
        "status",
    ),
)  # fmt: skip


def _own_credentials(subject: Subject) -> Q:
    user = subject.user
    signed_in = user is not None and user.is_authenticated and user.pk is not None
    return Q(person__account=user) if signed_in else Q(pk__in=[])


register_scope(
    Scope("own_credentials", "credentials", _("My credentials"), _own_credentials, actors=frozenset({MEMBER}))
)


def _perms(actions: tuple[str, ...], models: tuple[str, ...]) -> list[str]:
    return [f"requirements.{action}_{model}" for action in actions for model in models]


_ALL = ("view", "add", "change", "delete")
grant("executive", *_perms(_ALL, ("credential", "credentialtype")))
grant("membership", *_perms(_ALL, ("credential",)), *_perms(("view", "add", "change"), ("credentialtype",)))
grant("education", *_perms(("view", "add", "change"), ("credential",)), *_perms(("view",), ("credentialtype",)))
for role in ("accounting", "read_only"):
    grant(role, *_perms(("view",), ("credential", "credentialtype")))
