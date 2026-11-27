# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the people module offers for reporting (D-0070, D-0131). Keys are public: never rename one without keeping
the old key in ``former_keys``."""

from django.db.models import Value
from django.db.models.functions import Coalesce, Concat, NullIf
from django.utils.translation import gettext_lazy as _

from open_ams.reporting import Field, FieldType, Relation, Source, register


def _display_name(prefix: str) -> Concat:
    """Preferred (or given) name and family name, as on the member page."""
    return Concat(
        Coalesce(NullIf(prefix + "preferred_name", Value("")), prefix + "given_name"),
        Value(" "),
        prefix + "family_name",
    )


def _contact_fields(*extra: Field) -> tuple[Field, ...]:
    return (
        *extra,
        Field("type", path="type__label", label=_("type"), groupable=True, personal=False),
        Field("type_code", path="type__code", label=_("type code"), groupable=True, personal=False),
        Field("is_preferred", groupable=True, personal=False),
    )


_OWNERS = (
    Relation("person", target="people", label=_("person")),
    Relation("organization", target="organizations", label=_("organization")),
)

register(
    Source(
        key="people",
        model="people.Person",
        label=_("People"),
        permission="people.view_person",
        fields=(
            Field("uuid"),
            Field("member_number"),
            Field("name", label=_("name"), type=FieldType.TEXT, expression=_display_name),
            Field("prefix"),
            Field("given_name"),
            Field("middle_name"),
            Field("family_name"),
            Field("suffix"),
            Field("preferred_name"),
            Field("birth_date", sensitive=True),
            Field("created_at", personal=False),
            Field("updated_at", personal=False),
        ),
        relations=(
            Relation("relationships", target="relationships", label=_("relationships"), many=True),
            Relation("email_addresses", target="email_addresses", label=_("email addresses"), many=True),
            Relation("phones", target="phones", label=_("phones"), many=True),
            Relation("addresses", target="addresses", label=_("addresses"), many=True),
        ),
    ),
    Source(
        key="organizations",
        model="people.Organization",
        label=_("Organizations"),
        permission="people.view_organization",
        fields=(
            Field("uuid", personal=False),
            Field("name", personal=False),
            Field("kind", groupable=True, personal=False),
            Field("created_at", personal=False),
            Field("updated_at", personal=False),
        ),
        relations=(
            Relation("parent", target="organizations", label=_("parent organization")),
            Relation("children", target="organizations", label=_("branches"), many=True),
            Relation("relationships", target="relationships", label=_("relationships"), many=True),
            Relation("email_addresses", target="email_addresses", label=_("email addresses"), many=True),
            Relation("phones", target="phones", label=_("phones"), many=True),
            Relation("addresses", target="addresses", label=_("addresses"), many=True),
        ),
    ),
    Source(
        key="relationships",
        model="people.Relationship",
        label=_("Relationships"),
        permission="people.view_relationship",
        fields=(
            Field("role", path="role__label", label=_("role"), groupable=True, personal=False),
            Field("role_code", path="role__code", label=_("role code"), groupable=True, personal=False),
            Field("start_date"),
            Field("end_date"),
            Field("is_primary", groupable=True, personal=False),
        ),
        relations=_OWNERS,
    ),
    Source(
        key="email_addresses",
        model="people.EmailAddress",
        label=_("Email addresses"),
        permission="people.view_emailaddress",
        fields=_contact_fields(Field("email")),
        relations=_OWNERS,
    ),
    Source(
        key="phones",
        model="people.Phone",
        label=_("Phones"),
        permission="people.view_phone",
        fields=_contact_fields(
            Field("number"),
            Field("extension"),
            Field("no_calls", groupable=True, personal=False),
            Field("no_texts", groupable=True, personal=False),
        ),
        relations=_OWNERS,
    ),
    Source(
        key="addresses",
        model="people.Address",
        label=_("Addresses"),
        permission="people.view_address",
        fields=_contact_fields(
            Field("line1"),
            Field("line2"),
            Field("line3"),
            Field("locality", groupable=True),
            Field("region", groupable=True),
            Field("postal_code", groupable=True),
            Field("country", groupable=True, personal=False),
            Field("no_mail", groupable=True, personal=False),
        ),
        relations=_OWNERS,
    ),
)
