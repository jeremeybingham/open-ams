# SPDX-License-Identifier: AGPL-3.0-or-later
"""The imports' part of the permission service (D-0106): starter-role grants. Importing also needs the permissions
of the records written; each importer checks those (``Importer.check_mapping``)."""

from open_ams.permissions import grant

_RUN = ("imports.add_importrun", "imports.view_importrun")
_MAPPINGS = (
    "imports.view_importmapping",
    "imports.add_importmapping",
    "imports.change_importmapping",
    "imports.delete_importmapping",
)

grant("executive", *_RUN, *_MAPPINGS)
grant("membership", *_RUN, *_MAPPINGS)
for role in ("accounting", "education", "read_only"):
    grant(role, "imports.view_importrun", "imports.view_importmapping")
