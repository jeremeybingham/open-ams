# SPDX-License-Identifier: AGPL-3.0-or-later
"""Custom field values: validation against their definitions, and who may see or edit them (D-0026, D-0106).

Models are imported inside the functions: this module loads with the package, before the app registry is ready.
"""

import datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from django.core.exceptions import ValidationError
from django.db import models
from django.utils.translation import gettext as _

from open_ams.permissions import DEFAULT_SEE, Access, Actor, FieldRule, Subject, service


def definitions_for(model: type[models.Model]) -> list[Any]:
    from django.contrib.contenttypes.models import ContentType

    from open_ams.core.models import CustomFieldDefinition

    kind = ContentType.objects.get_for_model(model, for_concrete_model=True)
    return list(CustomFieldDefinition.objects.filter(record_kind=kind))


def validate_custom(model: type[models.Model], values: Any) -> dict[str, Any]:
    """Check custom field values against the model's definitions; return them cleaned (dates as ISO text, numbers
    as numbers). Raises ``ValidationError`` naming each bad key.

    A key with no definition is refused. A value for an inactive definition is kept as it is, unchecked. A required
    field must have a value; an empty value (``None`` or ``""``) is dropped.
    """
    if values in (None, ""):
        values = {}
    if not isinstance(values, dict):
        raise ValidationError({"custom": _("Custom fields must be a mapping of keys to values.")})
    definitions = {d.key: d for d in definitions_for(model)}
    errors: dict[str, str] = {}
    cleaned: dict[str, Any] = {}
    for key, value in values.items():
        definition = definitions.get(key)
        if definition is None:
            errors[key] = _("There is no custom field with this key.")
            continue
        if value is None or value == "":
            continue
        if not definition.active:
            cleaned[key] = value
            continue
        try:
            cleaned[key] = _clean_value(definition, value)
        except ValueError as error:
            errors[key] = str(error)
    for key, definition in definitions.items():
        if definition.active and definition.required and key not in cleaned and key not in errors:
            errors[key] = _("This field is required.")
    if errors:
        raise ValidationError({"custom": [f"{key}: {text}" for key, text in sorted(errors.items())]})
    return cleaned


def _clean_value(definition: Any, value: Any) -> Any:
    from open_ams.core.models import CustomFieldDefinition

    kind = definition.type
    if kind == CustomFieldDefinition.Type.TEXT:
        if not isinstance(value, str):
            raise ValueError(_("Enter text."))
        return value
    if kind == CustomFieldDefinition.Type.NUMBER:
        if isinstance(value, bool):
            raise ValueError(_("Enter a number."))
        try:
            number = Decimal(str(value))
        except InvalidOperation:
            raise ValueError(_("Enter a number.")) from None
        if not number.is_finite():
            raise ValueError(_("Enter a number."))
        # JSON keeps numbers; whole numbers stay exact as integers. Custom numbers are never money (D-0021).
        return int(number) if number == number.to_integral_value() else float(number)
    if kind == CustomFieldDefinition.Type.DATE:
        if isinstance(value, datetime.datetime):
            raise ValueError(_("Enter a date, not a date and time."))
        if isinstance(value, datetime.date):
            return value.isoformat()
        try:
            return datetime.date.fromisoformat(str(value)).isoformat()
        except ValueError:
            raise ValueError(_("Enter a date as YYYY-MM-DD.")) from None
    if kind == CustomFieldDefinition.Type.CHOICE:
        if value not in definition.choices:
            raise ValueError(_("Choose one of the listed values."))
        return value
    if kind == CustomFieldDefinition.Type.BOOLEAN:
        if not isinstance(value, bool):
            raise ValueError(_("Enter yes or no."))
        return value
    raise ValueError(_("Unknown field type."))


def custom_field_access(subject: Subject, definition: Any) -> Access:
    """What the subject may do with one custom field, through the permission service (D-0106).

    The definition's ``see`` and ``edit`` lists make the field rule; staff and API clients also need the record's
    view permission to see it and its change permission to edit it.
    """
    see = frozenset(Actor(a) for a in definition.see) or DEFAULT_SEE
    edit = frozenset(Actor(a) for a in definition.edit) if definition.edit else None
    rule = FieldRule("", definition.key, see=see, edit=edit)
    opts = definition.record_kind.model_class()._meta
    return service.rule_access(
        subject,
        rule,
        permissions=[f"{opts.app_label}.view_{opts.model_name}"],
        change_permission=f"{opts.app_label}.change_{opts.model_name}",
    )
