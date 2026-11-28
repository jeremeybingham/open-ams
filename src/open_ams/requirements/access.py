# SPDX-License-Identifier: AGPL-3.0-or-later
"""The requirements module's part of the permission service (D-0106, D-0165, D-0166): field rules, the member's
own-records scopes and the starter-role grants.

Members see their own credentials (type, number, region, issuer, dates, status), not how they were last checked.
They see their own evidence (kind, title, provider, hours, date, file, where it came from, whether and when it was
approved; not the staff note) and fill in those fields when they submit evidence in the portal. Deciding a member's
submission needs ``requirements.decide_evidence``: the membership and education roles hold it.
Credential types are configuration: the membership role may add and change them, only the executive role may delete
one. The membership and education roles keep credentials (education staff record designations); accounting and
read-only staff see them.

Requirements (D-0039, D-0167): members see the rules that apply to them (label, description, type, hours, cycle) and
their own statuses; they do not see exemptions (the reason may be private), only that they are exempt. The executive,
membership and education roles keep rules and grant exemptions; accounting and read-only staff see them. Nobody
edits a status: the engine writes it. Reminders sent and sanctions prepared (D-0168) are written by the nightly job
only; every staff role that sees statuses sees them, members do not.
"""

from django.db.models import Q
from django.utils.translation import gettext_lazy as _

from open_ams.permissions import Actor, FieldRule, Scope, Subject, grant, register_rule, register_scope

STAFF, MEMBER, SYNC = Actor.STAFF, Actor.MEMBER, Actor.SYNC
_SEEN_BY_MEMBER = frozenset({STAFF, MEMBER, SYNC})
_EDITED_BY_STAFF = frozenset({STAFF, SYNC})
_SUBMITTED_BY_MEMBER = frozenset({STAFF, MEMBER, SYNC})


def _member_sees(source: str, *fields: str) -> list[FieldRule]:
    return [FieldRule(source, f, see=_SEEN_BY_MEMBER, edit=_EDITED_BY_STAFF) for f in fields]


register_rule(
    *_member_sees("credential_types", "code", "label", "kind", "description"),
    *_member_sees(
        "credentials",
        "uuid", "type", "type_code", "kind", "issuer", "issuer_name", "number", "region", "issued_on", "expires_on",
        "status",
    ),
    *_member_sees("evidence_kinds", "code", "label", "description"),
    *_member_sees("evidence", "uuid", "kind_code", "source", "status", "decided_at", "has_file"),
    *_member_sees(
        "requirement_rules", "code", "label", "description", "rule_type", "hours", "cycle_kind", "cycle_months",
        "new_member_days",
    ),
    *_member_sees(
        "requirement_statuses", "rule", "rule_code", "cycle_start", "cycle_end", "deadline", "state", "met_on",
        "progress",
    ),
    *[
        FieldRule("evidence", f, see=_SEEN_BY_MEMBER, edit=_SUBMITTED_BY_MEMBER)
        for f in ("kind", "title", "provider", "hours", "completed_on", "file_name")
    ],
)  # fmt: skip


def _own_records(subject: Subject) -> Q:
    user = subject.user
    signed_in = user is not None and user.is_authenticated and user.pk is not None
    return Q(person__account=user) if signed_in else Q(pk__in=[])


register_scope(
    Scope("own_credentials", "credentials", _("My credentials"), _own_records, actors=frozenset({MEMBER})),
    Scope("own_evidence", "evidence", _("My evidence"), _own_records, actors=frozenset({MEMBER})),
    Scope(
        "own_requirement_statuses", "requirement_statuses", _("My requirements"), _own_records,
        actors=frozenset({MEMBER}),
    ),
)  # fmt: skip


def _perms(actions: tuple[str, ...], models: tuple[str, ...]) -> list[str]:
    return [f"requirements.{action}_{model}" for action in actions for model in models]


_ALL = ("view", "add", "change", "delete")
grant(
    "executive",
    *_perms(_ALL, ("credential", "credentialtype", "evidence", "evidencekind")),
    *_perms(_ALL, ("requirementrule", "requirementexemption")),
    *_perms(("view",), ("requirementstatus", "reminder", "sanction")),
    "requirements.decide_evidence",
)
grant(
    "membership",
    *_perms(_ALL, ("credential", "evidence")),
    *_perms(("view", "add", "change"), ("credentialtype", "evidencekind")),
    *_perms(("view", "add", "change"), ("requirementrule",)),
    *_perms(_ALL, ("requirementexemption",)),
    *_perms(("view",), ("requirementstatus", "reminder", "sanction")),
    "requirements.decide_evidence",
)
grant(
    "education",
    *_perms(("view", "add", "change"), ("credential",)),
    *_perms(_ALL, ("evidence",)),
    *_perms(("view",), ("credentialtype",)),
    *_perms(("view", "add", "change"), ("evidencekind", "requirementrule")),
    *_perms(_ALL, ("requirementexemption",)),
    *_perms(("view",), ("requirementstatus", "reminder", "sanction")),
    "requirements.decide_evidence",
)
_SEEN = ("credential", "credentialtype", "evidence", "evidencekind", "requirementrule", "requirementexemption")
for role in ("accounting", "read_only"):
    grant(role, *_perms(("view",), (*_SEEN, "requirementstatus", "reminder", "sanction")))
