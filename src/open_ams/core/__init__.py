# SPDX-License-Identifier: AGPL-3.0-or-later
"""The platform pieces every module stands on: code lists, custom fields, sensitive-field switches (D-0026, D-0033,
D-0101).

- **Code lists** (D-0033): lists staff may change are tables built on ``open_ams.core.models.CodeList`` (code, label,
  order, active flag). Lists that drive logic are Python enums (``models.TextChoices``) instead.
- **Custom fields** (D-0026): a model staff may extend inherits ``open_ams.core.models.HasCustomFields`` and gets a
  ``custom`` JSON field with a GIN index. ``CustomFieldDefinition`` rows describe the keys; ``full_clean()`` (forms,
  imports, the API) validates the values against them (``validate_custom``). Who sees and edits a custom field goes
  through the permission service (``custom_field_access``).
- **Sensitive fields** (D-0101): a ``SensitiveField`` row turns one sensitive catalogue field on for the association;
  without it the field is hidden from everyone (the switch is registered in ``access.py``).
"""

from open_ams.core.custom import custom_field_access, validate_custom

__all__ = ["custom_field_access", "validate_custom"]
