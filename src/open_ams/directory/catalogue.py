# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the directory adds to reporting (D-0070, D-0193): whether a person opted out of the directory, for staff
lists and reports. Keys are public."""

from django.db.models import Exists, OuterRef
from django.utils.translation import gettext_lazy as _

from open_ams.reporting import Field, FieldType, extend


def _opted_out(prefix: str) -> Exists:
    from open_ams.directory.models import OptOut

    return Exists(OptOut.objects.filter(person=OuterRef(prefix + "pk")))


extend(
    "people",
    fields=(
        Field(
            "directory_opt_out",
            label=_("opted out of the directory"),
            type=FieldType.BOOLEAN,
            expression=_opted_out,
            groupable=True,
            personal=False,
        ),
    ),
)
