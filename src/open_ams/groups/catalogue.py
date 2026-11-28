# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the groups module offers for reporting (D-0070, D-0131). Keys are public: never rename one without keeping
the old key in ``former_keys``."""

from django.utils.translation import gettext_lazy as _

from open_ams.reporting import Field, Relation, Source, extend, register

register(
    Source(
        key="groups",
        model="groups.Group",
        label=_("Groups"),
        permission="groups.view_group",
        fields=(
            Field("uuid", personal=False),
            Field("name", personal=False),
            Field("type", path="type__label", label=_("type"), groupable=True, personal=False),
            Field("type_code", path="type__code", label=_("type code"), groupable=True, personal=False),
            Field("description", personal=False),
            Field("start_date", personal=False),
            Field("end_date", personal=False),
            Field("visibility", groupable=True, personal=False),
            Field("created_at", personal=False),
            Field("updated_at", personal=False),
        ),
        relations=(
            Relation("parent", target="groups", label=_("parent group")),
            Relation("children", target="groups", label=_("subgroups"), many=True),
            Relation("memberships", target="group_memberships", label=_("members"), many=True),
        ),
    ),
    Source(
        key="group_memberships",
        model="groups.GroupMembership",
        label=_("Group memberships"),
        permission="groups.view_groupmembership",
        fields=(
            Field("position", path="position__label", label=_("position"), groupable=True, personal=False),
            Field("position_code", path="position__code", label=_("position code"), groupable=True, personal=False),
            Field("start_date", dated=True),
            Field("end_date", dated=True),
        ),
        relations=(
            Relation("group", target="groups", label=_("group")),
            Relation("person", target="people", label=_("person")),
        ),
    ),
)

# Groups sit above people (D-0024), so the relation from a person to their terms is added here.
extend("people", relations=(Relation("group_memberships", target="group_memberships", label=_("groups"), many=True),))
