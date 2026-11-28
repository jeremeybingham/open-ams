# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the requirements module offers for reporting (D-0070, D-0131). Keys are public: never rename one without
keeping the old key in ``former_keys``. A credential's issue and expiry dates are ``dated`` (as-of reports use them,
D-0152); its status is the current one, and the change history keeps the earlier values."""

from django.utils.translation import gettext_lazy as _

from open_ams.reporting import Field, Relation, Source, extend, register
from open_ams.requirements.models import CredentialKind, CredentialSource, CredentialStatus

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
