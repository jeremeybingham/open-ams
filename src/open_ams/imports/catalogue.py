# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the imports offer for reporting (D-0070): the import runs and their counts, not the rows (personal data)."""

from django.utils.translation import gettext_lazy as _

from open_ams.reporting import Field, Source, register

register(
    Source(
        key="import_runs",
        model="imports.ImportRun",
        label=_("Imports"),
        permission="imports.view_importrun",
        fields=(
            Field("importer", groupable=True, personal=False),
            Field("filename"),
            Field("status", groupable=True, personal=False),
            Field("row_count", personal=False, summable=True),
            Field("created_at", personal=False),
            Field("tested_at", personal=False),
            Field("started_at", personal=False),
            Field("finished_at", personal=False),
        ),
    )
)
