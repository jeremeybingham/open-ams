# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the staffwork module offers for reporting (D-0070, D-0131, D-0205). Keys are public: never rename one without
keeping the old key in ``former_keys``. Notes and tasks are for staff only (no field rule reaches members or API
clients)."""

from django.utils.translation import gettext_lazy as _

from open_ams.reporting import Field, FieldType, Relation, Source, extend, register

register(
    Source(
        key="notes",
        model="staffwork.Note",
        label=_("Notes"),
        permission="staffwork.view_note",
        fields=(
            Field("body", label=_("note")),
            Field("pinned", groupable=True, personal=False),
            Field("author", path="author__email", label=_("author"), type=FieldType.TEXT, personal=False),
            Field("created_at", personal=False, dated=True),
            Field("updated_at", personal=False),
        ),
        relations=(
            Relation("person", target="people", label=_("person")),
            Relation("organization", target="organizations", label=_("organization")),
        ),
    ),
    Source(
        key="tasks",
        model="staffwork.Task",
        label=_("Tasks"),
        permission="staffwork.view_task",
        fields=(
            Field("title", label=_("task")),
            Field("details"),
            Field("assignee", path="assignee__email", label=_("assigned to"), type=FieldType.TEXT, personal=False),
            Field("due_date", label=_("due"), personal=False, dated=True),
            Field("done_at", label=_("done"), personal=False, dated=True),
            Field("created_at", personal=False, dated=True),
            Field("updated_at", personal=False),
        ),
    ),
)

# Staffwork sits above people (D-0024), so the relations from a person or an organization to their notes are added here.
extend("people", relations=(Relation("notes", target="notes", label=_("notes"), many=True),))
extend("organizations", relations=(Relation("notes", target="notes", label=_("notes"), many=True),))
