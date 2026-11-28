# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the documents module offers for reporting (D-0070, D-0169). Keys are public: never rename one without keeping
the old key in ``former_keys``."""

from django.db.models import BooleanField, ExpressionWrapper, Q
from django.utils.translation import gettext_lazy as _

from open_ams.documents.models import BatchState
from open_ams.reporting import Field, FieldType, Relation, Source, register

register(
    Source(
        key="documents",
        model="documents.Document",
        label=_("Letters and certificates"),
        permission="documents.view_document",
        fields=(
            Field("uuid", personal=False),
            Field("kind", groupable=True, personal=False),
            Field("title", groupable=True),
            Field("name"),
            Field("issued_on"),
            Field("check_code"),
            Field(
                "valid", label=_("valid"), type=FieldType.BOOLEAN, groupable=True, personal=False,
                expression=lambda prefix: ExpressionWrapper(
                    Q(**{f"{prefix}withdrawn_at__isnull": True}), output_field=BooleanField()
                ),
            ),
            Field("withdrawn_at"),
            Field("withdrawn_reason"),
            Field("created_at", personal=False),
        ),
        relations=(
            Relation("person", target="people", label=_("person")),
            Relation("batch", target="document_batches", label=_("batch")),
        ),
    ),
    Source(
        key="document_batches",
        model="documents.DocumentBatch",
        label=_("Document batches"),
        permission="documents.view_documentbatch",
        fields=(
            Field("kind", groupable=True, personal=False),
            Field("title", personal=False),
            Field("state", choices=tuple(BatchState.choices), groupable=True, personal=False),
            Field("issued", summable=True, personal=False),
            Field("skipped", summable=True, personal=False),
            Field("created_at", personal=False),
            Field("finished_at", personal=False),
        ),
        relations=(Relation("documents", target="documents", label=_("documents"), many=True),),
    ),
)  # fmt: skip
