# SPDX-License-Identifier: AGPL-3.0-or-later
"""The platform's part of the permission service: the sensitive-field switch (D-0101) and starter-role grants."""

from open_ams.permissions import grant, register_sensitive_switch
from open_ams.reporting import ResolvedField


def sensitive_field_on(resolved: ResolvedField) -> bool:
    """Whether the association has turned this sensitive field on (a ``SensitiveField`` row for its own source)."""
    from open_ams.core.models import SensitiveField

    return SensitiveField.objects.filter(source=resolved.sources[-1].key, field=resolved.field.key).exists()


register_sensitive_switch(sensitive_field_on)

_DEFINITIONS = ("core.view_customfielddefinition",)
_MANAGE = (
    "core.add_customfielddefinition",
    "core.change_customfielddefinition",
    "core.delete_customfielddefinition",
    "core.view_sensitivefield",
    "core.add_sensitivefield",
    "core.delete_sensitivefield",
)

grant("executive", *_DEFINITIONS, *_MANAGE)
for role in ("membership", "accounting", "education", "read_only"):
    grant(role, *_DEFINITIONS)
