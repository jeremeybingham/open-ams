# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the memberships module offers for reporting (D-0070, D-0131). Keys are public: never rename one without
keeping the old key in ``former_keys``. Join, end and term dates are ``dated`` (as-of reports use them, D-0152);
the status is the current one; its history is the ``membership_status_changes`` source, whose effective day is
dated. Status choices show the built-in labels; staff renames (``StatusLabel``) show on staff screens."""

import datetime

from django.utils.translation import gettext_lazy as _

from open_ams.memberships.models import (
    HolderKind,
    MembershipBatch,
    MembershipTerm,
    MoveSource,
    Status,
    StatusChange,
    TermRule,
    latest_term_end,
)
from open_ams.reporting import Field, FieldType, Relation, Source, extend, register
from open_ams.reporting.filters import FilterError, RelativeDate, register_relative_date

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
            Field("applications_open", groupable=True, personal=False),
        ),
        relations=(
            Relation("memberships", target="memberships", label=_("memberships"), many=True),
            Relation("applications", target="membership_applications", label=_("applications"), many=True),
        ),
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
            Relation("status_changes", target="membership_status_changes", label=_("status changes"), many=True),
            Relation("application", target="membership_applications", label=_("application")),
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
            Field("note"),
            Field("created_at", label=_("recorded"), personal=False),
        ),
        relations=(Relation("membership", target="memberships", label=_("membership")),),
    ),
    Source(
        key="membership_status_changes",
        model="memberships.StatusChange",
        label=_("Membership status changes"),
        permission="memberships.view_statuschange",
        fields=(
            Field("from_status", choices=tuple(Status.choices), groupable=True),
            Field("to_status", choices=tuple(Status.choices), groupable=True),
            Field("reason", path="reason__label", label=_("reason"), groupable=True, personal=False),
            Field("reason_code", path="reason__code", label=_("reason code"), groupable=True, personal=False),
            Field("note"),
            Field("effective_on", dated=True),
            Field("state", choices=tuple(StatusChange.State.choices), groupable=True),
            Field("source", choices=tuple(MoveSource.choices), groupable=True),
            Field("applied_at"),
            Field("created_at"),
        ),
        relations=(
            Relation("membership", target="memberships", label=_("membership")),
            Relation("batch", target="membership_batches", label=_("batch")),
        ),
    ),
    Source(
        key="membership_batches",
        model="memberships.MembershipBatch",
        label=_("Membership batches"),
        permission="memberships.view_membershipbatch",
        fields=(
            Field("title", personal=False),
            Field("to_status", choices=tuple(Status.choices), groupable=True, personal=False),
            Field("reason", path="reason__label", label=_("reason"), groupable=True, personal=False),
            Field("effective_on", personal=False),
            Field("state", choices=tuple(MembershipBatch.State.choices), groupable=True, personal=False),
            Field("source", choices=tuple(MoveSource.choices), groupable=True, personal=False),
            Field("created_at", personal=False),
            Field("decided_at", personal=False),
        ),
        relations=(Relation("changes", target="membership_status_changes", label=_("status changes"), many=True),),
    ),
)

register(
    Source(
        key="membership_applications",
        model="memberships.Application",
        label=_("Membership applications"),
        permission="memberships.view_application",
        fields=(
            Field("type", path="type__label", label=_("membership type"), groupable=True, personal=False),
            Field("type_code", path="type__code", label=_("membership type code"), groupable=True, personal=False),
            Field(
                "status",
                path="membership__status",
                label=_("status"),
                choices=tuple(Status.choices),
                groupable=True,
                help_text=_("Where the application stands: its membership's status."),
            ),
            Field("submitted_at"),
            Field("checked_at"),
            Field("decided_at"),
            Field("decision_note"),
        ),
        relations=(
            Relation("membership", target="memberships", label=_("membership")),
            Relation("person", target="people", label=_("person")),
            Relation("membership_type", target="membership_types", path="type", label=_("membership type")),
            Relation("steps", target="membership_application_steps", label=_("checklist steps"), many=True),
        ),
    ),
    Source(
        key="membership_application_steps",
        model="memberships.ApplicationStep",
        label=_("Membership application steps"),
        permission="memberships.view_applicationstep",
        fields=(
            Field("step", path="step__label", label=_("step"), groupable=True, personal=False),
            Field("step_code", path="step__code", label=_("step code"), groupable=True, personal=False),
            Field("done_at"),
        ),
        relations=(Relation("application", target="membership_applications", label=_("application")),),
    ),
)

# Memberships sit above people (D-0024), so the relations from a person or organization are added here.
extend(
    "people",
    relations=(
        Relation("memberships", target="memberships", label=_("memberships"), many=True),
        Relation(
            "membership_applications",
            target="membership_applications",
            path="applications",
            label=_("applications"),
            many=True,
        ),
    ),
)
extend(
    "organizations",
    relations=(
        Relation("memberships", target="memberships", label=_("memberships"), many=True),
        Relation(
            "association_memberships", target="memberships", label=_("memberships with this association"), many=True
        ),
    ),
)


def _membership_year(today, code):
    """The term of a calendar-term type that is running on ``today`` (D-0170)."""
    from open_ams.memberships.models import MembershipType
    from open_ams.memberships.terms import term_end

    found = MembershipType.objects.filter(code=code, term_rule=TermRule.CALENDAR).first()
    if found is None:
        raise FilterError(_("“%(code)s” is not a membership type with a fixed renewal date.") % {"code": code})
    start = datetime.date(today.year, found.renewal_month, found.renewal_day)
    if start > today:
        start = start.replace(year=today.year - 1)
    end = term_end(found, start)
    while end < today:  # terms longer or shorter than a year
        start, end = end + datetime.timedelta(days=1), term_end(found, end + datetime.timedelta(days=1))
    return start, end


def _calendar_types() -> list[tuple[str, str]]:
    from open_ams.memberships.models import MembershipType

    return list(MembershipType.objects.filter(term_rule=TermRule.CALENDAR).values_list("code", "label"))


register_relative_date(
    RelativeDate(
        "membership_year", _("this membership year of type …"), _membership_year, argument="choice",
        argument_label=_("membership type"), options=_calendar_types,
    )
)  # fmt: skip
