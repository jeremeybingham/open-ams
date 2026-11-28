# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the memberships module offers for reporting (D-0070, D-0131). Keys are public: never rename one without
keeping the old key in ``former_keys``. Join, end and term dates are ``dated`` (as-of reports use them, D-0152);
the status is the current one until the lifecycle's status changes (#69) give it history."""

from django.utils.translation import gettext_lazy as _

from open_ams.memberships.models import HolderKind, MembershipTerm, Status, TermRule, latest_term_end
from open_ams.reporting import Field, FieldType, Relation, Source, extend, register

register(
    Source(
        key="membership_types",
        model="memberships.MembershipType",
        label=_("Membership types"),
        permission="memberships.view_membershiptype",
        fields=(
            Field("code", groupable=True, personal=False),
            Field("label", groupable=True, personal=False),
            Field("description", personal=False),
            Field("active", groupable=True, personal=False),
            Field("holder_kind", choices=tuple(HolderKind.choices), groupable=True, personal=False),
            Field("term_rule", choices=tuple(TermRule.choices), groupable=True, personal=False),
            Field("term_months", personal=False),
            Field("grace_days", personal=False),
        ),
        relations=(Relation("memberships", target="memberships", label=_("memberships"), many=True),),
    ),
    Source(
        key="memberships",
        model="memberships.Membership",
        label=_("Memberships"),
        permission="memberships.view_membership",
        fields=(
            Field("uuid", personal=False),
            Field("type", path="type__label", label=_("membership type"), groupable=True, personal=False),
            Field("type_code", path="type__code", label=_("membership type code"), groupable=True, personal=False),
            Field("status", choices=tuple(Status.choices), groupable=True),
            Field("joined_on", dated=True),
            Field("ended_on", dated=True),
            Field(
                "term_end",
                label=_("latest term ends"),
                type=FieldType.DATE,
                expression=latest_term_end,
                help_text=_("The end date of the membership's latest term."),
            ),
            Field("created_at", personal=False),
            Field("updated_at", personal=False),
        ),
        relations=(
            Relation("membership_type", target="membership_types", path="type", label=_("membership type")),
            Relation("person", target="people", label=_("person")),
            Relation("organization", target="organizations", label=_("organization")),
            Relation("association", target="organizations", label=_("association")),
            Relation("terms", target="membership_terms", label=_("terms"), many=True),
        ),
    ),
    Source(
        key="membership_terms",
        model="memberships.MembershipTerm",
        label=_("Membership terms"),
        permission="memberships.view_membershipterm",
        fields=(
            Field("start_date", dated=True),
            Field("end_date", dated=True),
            Field("granted", choices=tuple(MembershipTerm.Granted.choices), groupable=True),
        ),
        relations=(Relation("membership", target="memberships", label=_("membership")),),
    ),
)

# Memberships sit above people (D-0024), so the relations from a person or organization are added here.
extend("people", relations=(Relation("memberships", target="memberships", label=_("memberships"), many=True),))
extend(
    "organizations",
    relations=(
        Relation("memberships", target="memberships", label=_("memberships"), many=True),
        Relation(
            "association_memberships", target="memberships", label=_("memberships with this association"), many=True
        ),
    ),
)
