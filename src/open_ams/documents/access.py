# SPDX-License-Identifier: AGPL-3.0-or-later
"""The documents module's part of the permission service (D-0106, D-0169).

Members see their own documents (kind, title, name, date, check code, whether withdrawn and why) and get new ones in
the portal: that is the member's ``edit`` on the ``kind`` field, so the field policy can turn it off. Staff with
``documents.add_document`` issue documents from the member page and request batches (``add_documentbatch``);
``documents.withdraw_document`` withdraws one issued in error. The executive and membership roles hold all of it,
education issues documents, accounting and read-only staff see them.
"""

from django.db.models import Q
from django.utils.translation import gettext_lazy as _

from open_ams.permissions import Actor, FieldRule, Scope, Subject, grant, register_rule, register_scope

STAFF, MEMBER, SYNC = Actor.STAFF, Actor.MEMBER, Actor.SYNC
_SEEN_BY_MEMBER = frozenset({STAFF, MEMBER, SYNC})
_STAFF_ONLY = frozenset({STAFF, SYNC})

register_rule(
    *[
        FieldRule("documents", f, see=_SEEN_BY_MEMBER, edit=_STAFF_ONLY)
        for f in ("uuid", "title", "name", "issued_on", "check_code", "withdrawn_at", "withdrawn_reason")
    ],
    FieldRule("documents", "kind", see=_SEEN_BY_MEMBER, edit=_SEEN_BY_MEMBER),
)


def _own_records(subject: Subject) -> Q:
    user = subject.user
    signed_in = user is not None and user.is_authenticated and user.pk is not None
    return Q(person__account=user) if signed_in else Q(pk__in=[])


register_scope(Scope("own_documents", "documents", _("My documents"), _own_records, actors=frozenset({MEMBER})))

_ISSUE = ("documents.view_document", "documents.add_document", "documents.view_documentbatch",
          "documents.add_documentbatch")  # fmt: skip
grant("executive", *_ISSUE, "documents.withdraw_document")
grant("membership", *_ISSUE, "documents.withdraw_document")
grant("education", *_ISSUE)
for role in ("accounting", "read_only"):
    grant(role, "documents.view_document", "documents.view_documentbatch")
