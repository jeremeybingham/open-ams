# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the requirements module offers for reporting (D-0070, D-0131). Keys are public: never rename one without
keeping the old key in ``former_keys``. A credential's issue and expiry dates are ``dated`` (as-of reports use them,
D-0152); its status is the current one, and the change history keeps the earlier values."""

from django.db.models import BooleanField, ExpressionWrapper, Q
from django.utils.translation import gettext_lazy as _

from open_ams.memberships.models import MembershipBatch
from open_ams.reporting import Field, FieldType, Relation, Source, extend, register
from open_ams.reporting.filters import FilterError, RelativeDate, register_relative_date
from open_ams.requirements.models import (
    CredentialKind,
    CredentialSource,
    CredentialStatus,
    CycleKind,
    EvidenceSource,
    EvidenceStatus,
    RequirementState,
    SanctionAction,
)

register(
    Source(
        key="credential_types",
        model="requirements.CredentialType",
        label=_("Credential types"),
        permission="requirements.view_credentialtype",
        fields=(
            Field("code", groupable=True, personal=False),
            Field("label", groupable=True, personal=False),
            Field("kind", choices=tuple(CredentialKind.choices), groupable=True, personal=False),
            Field("description", personal=False),
            Field("active", groupable=True, personal=False),
        ),
        relations=(Relation("credentials", target="credentials", label=_("credentials"), many=True),),
    ),
    Source(
        key="credentials",
        model="requirements.Credential",
        label=_("Credentials"),
        permission="requirements.view_credential",
        fields=(
            Field("uuid", personal=False),
            Field("type", path="type__label", label=_("credential type"), groupable=True, personal=False),
            Field("type_code", path="type__code", label=_("credential type code"), groupable=True, personal=False),
            Field(
                "kind", path="type__kind", label=_("kind"), choices=tuple(CredentialKind.choices), groupable=True,
                personal=False,
            ),
            Field("issuer", path="issuer__name", label=_("issuer"), groupable=True),
            Field("issuer_name", groupable=True),
            Field("number"),
            Field("region", groupable=True),
            Field("issued_on", dated=True),
            Field("expires_on", dated=True),
            Field("status", choices=tuple(CredentialStatus.choices), groupable=True),
            Field("source", choices=tuple(CredentialSource.choices), groupable=True),
            Field("checked_at"),
            Field("checked_against", groupable=True),
            Field("check_note"),
            Field("created_at", personal=False),
            Field("updated_at", personal=False),
        ),
        relations=(
            Relation("credential_type", target="credential_types", path="type", label=_("credential type")),
            Relation("person", target="people", label=_("person")),
            Relation("issuing_organization", target="organizations", path="issuer", label=_("issuing organization")),
        ),
    ),
)  # fmt: skip

# Requirements sit above people (D-0024), so the relations from a person or an issuer are added here.
extend("people", relations=(Relation("credentials", target="credentials", label=_("credentials"), many=True),))
extend(
    "organizations",
    relations=(Relation("credentials_issued", target="credentials", label=_("credentials issued"), many=True),),
)

register(
    Source(
        key="evidence_kinds",
        model="requirements.EvidenceKind",
        label=_("Evidence kinds"),
        permission="requirements.view_evidencekind",
        fields=(
            Field("code", groupable=True, personal=False),
            Field("label", groupable=True, personal=False),
            Field("description", personal=False),
            Field("active", groupable=True, personal=False),
        ),
        relations=(Relation("evidence", target="evidence", label=_("evidence"), many=True),),
    ),
    Source(
        key="evidence",
        model="requirements.Evidence",
        label=_("Evidence"),
        permission="requirements.view_evidence",
        fields=(
            Field("uuid", personal=False),
            Field("kind", path="kind__label", label=_("kind"), groupable=True, personal=False),
            Field("kind_code", path="kind__code", label=_("kind code"), groupable=True, personal=False),
            Field("title", groupable=True),
            Field("provider", groupable=True),
            Field("hours", summable=True),
            Field("completed_on"),
            Field("source", choices=tuple(EvidenceSource.choices), groupable=True),
            Field("status", choices=tuple(EvidenceStatus.choices), groupable=True),
            Field("file_name"),
            Field(
                "has_file", type=FieldType.BOOLEAN, label=_("has a file"), groupable=True,
                expression=lambda p: ExpressionWrapper(~Q(**{p + "file": ""}), output_field=BooleanField()),
            ),
            Field("origin", path="origin_type__model", label=_("made by"), groupable=True, personal=False),
            Field("decided_at"),
            Field("decision_note"),
            Field("created_at", personal=False),
            Field("updated_at", personal=False),
        ),
        relations=(
            Relation("evidence_kind", target="evidence_kinds", path="kind", label=_("evidence kind")),
            Relation("person", target="people", label=_("person")),
        ),
    ),
)  # fmt: skip

extend("people", relations=(Relation("evidence", target="evidence", label=_("evidence"), many=True),))

register(
    Source(
        key="requirement_rules",
        model="requirements.RequirementRule",
        label=_("Requirement rules"),
        permission="requirements.view_requirementrule",
        fields=(
            Field("code", groupable=True, personal=False),
            Field("label", groupable=True, personal=False),
            Field("description", personal=False),
            Field("active", groupable=True, personal=False),
            Field("rule_type", groupable=True, personal=False),
            Field("hours", personal=False),
            Field("credential_type", path="credential_type__label", label=_("credential type"), personal=False),
            Field("region", groupable=True, personal=False),
            Field("valid_months", personal=False),
            Field("cycle_kind", choices=tuple(CycleKind.choices), groupable=True, personal=False),
            Field("cycle_months", personal=False),
            Field("cycle_starts_on", personal=False),
            Field("new_member_days", personal=False),
            Field("window_counts_for_next_cycle", personal=False),
            Field("suspend_after_days", personal=False),
            Field("terminate_after_days", personal=False),
            Field("created_at", personal=False),
            Field("updated_at", personal=False),
        ),
        relations=(
            Relation("statuses", target="requirement_statuses", label=_("statuses"), many=True),
            Relation("exemptions", target="requirement_exemptions", label=_("exemptions"), many=True),
            Relation("sanctions", target="requirement_sanctions", label=_("sanctions"), many=True),
        ),
    ),
    Source(
        key="requirement_statuses",
        model="requirements.RequirementStatus",
        label=_("Requirement statuses"),
        permission="requirements.view_requirementstatus",
        fields=(
            Field("rule", path="rule__label", label=_("requirement"), groupable=True, personal=False),
            Field("rule_code", path="rule__code", label=_("requirement code"), groupable=True, personal=False),
            Field("cycle_start", groupable=True),
            Field("cycle_end", groupable=True),
            Field("deadline", groupable=True),
            Field("state", choices=tuple(RequirementState.choices), groupable=True),
            Field("met_on"),
            Field("progress", summable=True),
            Field("calculated_at", personal=False),
        ),
        relations=(
            Relation("requirement_rule", target="requirement_rules", path="rule", label=_("requirement rule")),
            Relation("person", target="people", label=_("person")),
        ),
    ),
    Source(
        key="requirement_exemptions",
        model="requirements.RequirementExemption",
        label=_("Requirement exemptions"),
        permission="requirements.view_requirementexemption",
        fields=(
            Field("rule", path="rule__label", label=_("requirement"), groupable=True, personal=False),
            Field("rule_code", path="rule__code", label=_("requirement code"), groupable=True, personal=False),
            Field("reason", groupable=True),
            Field("starts_on"),
            Field("ends_on"),
            Field("created_at", personal=False),
            Field("updated_at", personal=False),
        ),
        relations=(
            Relation("requirement_rule", target="requirement_rules", path="rule", label=_("requirement rule")),
            Relation("person", target="people", label=_("person")),
        ),
    ),
)  # fmt: skip

extend(
    "people",
    relations=(
        Relation("requirement_statuses", target="requirement_statuses", label=_("requirement statuses"), many=True),
        Relation(
            "requirement_exemptions", target="requirement_exemptions", label=_("requirement exemptions"), many=True
        ),
    ),
)

register(
    Source(
        key="requirement_reminders",
        model="requirements.Reminder",
        label=_("Requirement and credential reminders"),
        permission="requirements.view_reminder",
        fields=(
            Field("rule", path="rule__label", label=_("requirement"), groupable=True, personal=False),
            Field("rule_code", path="rule__code", label=_("requirement code"), groupable=True, personal=False),
            Field(
                "credential_type", path="credential__type__label", label=_("credential type"), groupable=True,
                personal=False,
            ),
            Field("due_on", groupable=True),
            Field("offset", groupable=True),
            Field(
                "sent", type=FieldType.BOOLEAN, label=_("sent"), groupable=True,
                expression=lambda p: ExpressionWrapper(
                    Q(**{p + "message__isnull": False}), output_field=BooleanField()
                ),
            ),
            Field("created_at"),
        ),
        relations=(Relation("person", target="people", label=_("person")),),
    ),
    Source(
        key="requirement_sanctions",
        model="requirements.Sanction",
        label=_("Requirement sanctions"),
        permission="requirements.view_sanction",
        fields=(
            Field("rule", path="rule__label", label=_("requirement"), groupable=True, personal=False),
            Field("rule_code", path="rule__code", label=_("requirement code"), groupable=True, personal=False),
            Field("cycle_start", groupable=True),
            Field("deadline", groupable=True),
            Field("action", choices=tuple(SanctionAction.choices), groupable=True),
            Field("sanction_on", groupable=True),
            Field(
                "batch_state", path="batch__state", label=_("batch state"),
                choices=tuple(MembershipBatch.State.choices), groupable=True,
            ),
            Field("created_at"),
        ),
        relations=(
            Relation("requirement_rule", target="requirement_rules", path="rule", label=_("requirement rule")),
            Relation("person", target="people", label=_("person")),
        ),
    ),
)  # fmt: skip

extend(
    "people",
    relations=(
        Relation("reminders", target="requirement_reminders", label=_("reminders"), many=True),
        Relation("sanctions", target="requirement_sanctions", label=_("requirement sanctions"), many=True),
    ),
)


def _requirement_cycle(today, code):
    """The current cycle of a requirement rule with fixed cycles (D-0170); rolling cycles differ per person."""
    from open_ams.requirements.engine import cycle_for
    from open_ams.requirements.models import RequirementRule

    rule = RequirementRule.objects.filter(code=code, cycle_kind=CycleKind.FIXED).first()
    if rule is None:
        raise FilterError(_("“%(code)s” is not a requirement with fixed cycles.") % {"code": code})
    return cycle_for(rule, today, today, None)


def _fixed_rules() -> list[tuple[str, str]]:
    from open_ams.requirements.models import RequirementRule

    return list(RequirementRule.objects.filter(cycle_kind=CycleKind.FIXED).values_list("code", "label"))


register_relative_date(
    RelativeDate(
        "requirement_cycle", _("the current cycle of requirement …"), _requirement_cycle, argument="choice",
        argument_label=_("requirement"), options=_fixed_rules,
    )
)  # fmt: skip
