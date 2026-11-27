# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the profile page shows and edits, all through the field policy (D-0106): a field the member may not see is
not shown, one they may only see is shown as text, and only fields they may edit go into a form.

The keys below are catalogue field keys of the people module (``open_ams/people/catalogue.py``); each is also the
name of the model field it edits.
"""

import datetime
from dataclasses import dataclass
from typing import Any

from django import forms
from django.core.exceptions import ValidationError
from django.db import models
from django.forms import modelform_factory
from django.utils.functional import Promise
from django.utils.translation import gettext_lazy as _

from open_ams.core.custom import custom_field_access, definitions_for, validate_custom
from open_ams.people.models import Address, ContactType, EmailAddress, Person, Phone
from open_ams.permissions import Access, Subject, can_edit, can_see

DETAILS = (
    "member_number",
    "prefix",
    "given_name",
    "middle_name",
    "family_name",
    "suffix",
    "preferred_name",
    "birth_date",
)

# What browsers may fill in (WCAG 2.2 1.3.5, identify input purpose).
AUTOCOMPLETE = {
    "given_name": "given-name",
    "middle_name": "additional-name",
    "family_name": "family-name",
    "prefix": "honorific-prefix",
    "suffix": "honorific-suffix",
    "preferred_name": "nickname",
    "birth_date": "bday",
    "email": "email",
    "number": "tel",
    "line1": "address-line1",
    "line2": "address-line2",
    "line3": "address-line3",
    "locality": "address-level2",
    "region": "address-level1",
    "postal_code": "postal-code",
    "country": "country",
}


@dataclass(frozen=True)
class Kind:
    """One kind of contact point on the profile page. ``key`` is the catalogue source and the URL part."""

    key: str
    model: type[models.Model]
    related: str
    label: str | Promise
    titles: tuple[str | Promise, str | Promise, str | Promise]  # add, edit, remove (whole phrases, for translators)
    fields: tuple[str, ...]
    main: str  # the section shows only when the member may see this field
    required: tuple[str, ...]  # adding and removing a row needs edit access to each of these

    def text(self, row: Any, sees: Any) -> str:
        if self.model is Phone:
            text = row.number if sees("number") else ""
            if text and row.extension and sees("extension"):
                text = f"{text} x{row.extension}"
            return text
        if self.model is Address:
            parts = ("line1", "line2", "line3", "locality", "region", "postal_code", "country")
            return ", ".join(getattr(row, p) for p in parts if getattr(row, p) and sees(p))
        return getattr(row, self.main)


KINDS = {
    kind.key: kind
    for kind in (
        Kind(
            "email_addresses",
            EmailAddress,
            "email_addresses",
            _("Email addresses"),
            (_("Add an email address"), _("Edit an email address"), _("Remove an email address")),
            ("email", "type", "is_preferred"),
            "email",
            ("email", "type"),
        ),
        Kind(
            "phones",
            Phone,
            "phones",
            _("Phones"),
            (_("Add a phone"), _("Edit a phone"), _("Remove a phone")),
            ("number", "extension", "type", "no_calls", "no_texts", "is_preferred"),
            "number",
            ("number", "type"),
        ),
        Kind(
            "addresses",
            Address,
            "addresses",
            _("Addresses"),
            (_("Add an address"), _("Edit an address"), _("Remove an address")),
            (
                "line1",
                "line2",
                "line3",
                "locality",
                "region",
                "postal_code",
                "country",
                "type",
                "no_mail",
                "is_preferred",
            ),
            "line1",
            ("line1", "type"),
        ),
    )
}


def editable(subject: Subject, source: str, keys: tuple[str, ...]) -> list[str]:
    return [key for key in keys if can_edit(subject, source, key)]


def visible(subject: Subject, source: str, keys: tuple[str, ...]) -> list[str]:
    return [key for key in keys if can_see(subject, source, key)]


def _widgets(model: type[models.Model], names: list[str]) -> dict[str, forms.Widget]:
    widgets: dict[str, forms.Widget] = {}
    for name in names:
        field = model._meta.get_field(name)
        attrs = {"autocomplete": AUTOCOMPLETE[name]} if name in AUTOCOMPLETE else {}
        if isinstance(field, models.DateField):
            widgets[name] = forms.DateInput(attrs={**attrs, "type": "date"}, format="%Y-%m-%d")
        elif isinstance(field, models.EmailField):
            widgets[name] = forms.EmailInput(attrs=attrs)
        elif isinstance(field, models.CharField) and name == "number":
            widgets[name] = forms.TextInput(attrs={**attrs, "type": "tel"})
        elif attrs:
            widgets[name] = forms.TextInput(attrs=attrs)
    return widgets


# --- the person's own details and custom fields ---


class DetailsForm(forms.ModelForm):
    """The person fields the member may edit, then the custom fields they may edit (``custom__<key>``)."""

    def __init__(self, *args: Any, custom: list[Any] = (), **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.custom_definitions = list(custom)
        for definition in self.custom_definitions:
            name = f"custom__{definition.key}"
            self.fields[name] = _custom_form_field(definition)
            value = self.instance.custom.get(definition.key)
            if isinstance(value, bool):
                self.initial[name] = "yes" if value else "no"
            elif value is not None:
                self.initial[name] = value

    def clean(self) -> dict[str, Any]:
        cleaned = super().clean()
        values = dict(self.instance.custom)
        for definition in self.custom_definitions:
            name = f"custom__{definition.key}"
            if name not in cleaned:
                continue  # the field has its own error already
            value = cleaned[name]
            if value in (None, ""):
                values.pop(definition.key, None)
            else:
                values[definition.key] = str(value) if isinstance(value, datetime.date) else value
        try:
            self.instance.custom = validate_custom(Person, values)
        except ValidationError as error:
            for message in error.message_dict.get("custom", []):
                key, _sep, text = message.partition(": ")
                name = f"custom__{key}"
                self.add_error(name if name in self.fields else None, text or message)
        return cleaned


def _custom_form_field(definition: Any) -> forms.Field:
    from open_ams.core.models import CustomFieldDefinition as Definition

    common = {"label": definition.label, "required": definition.required, "help_text": definition.help_text}
    match definition.type:
        case Definition.Type.NUMBER:
            return forms.DecimalField(**common)
        case Definition.Type.DATE:
            return forms.DateField(**common, widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"))
        case Definition.Type.CHOICE:
            return forms.ChoiceField(**common, choices=[("", _("Not set")), *((c, c) for c in definition.choices)])
        case Definition.Type.BOOLEAN:
            return forms.TypedChoiceField(
                **common,
                choices=[("", _("Not set")), ("yes", _("Yes")), ("no", _("No"))],
                coerce=lambda value: value == "yes",
                empty_value=None,
            )
    return forms.CharField(**common)


def custom_fields(subject: Subject) -> list[tuple[Any, Access]]:
    """The person custom fields the member may see, with their access; inactive ones are shown, never edited."""
    fields = []
    for definition in definitions_for(Person):
        access = custom_field_access(subject, definition)
        if access >= Access.VIEW:
            fields.append((definition, access if definition.active else Access.VIEW))
    return fields


def details_form(subject: Subject, person: Person, data: Any = None) -> DetailsForm | None:
    names = editable(subject, "people", DETAILS)
    custom = [definition for definition, access in custom_fields(subject) if access >= Access.EDIT]
    if not names and not custom:
        return None
    form_class = modelform_factory(Person, form=DetailsForm, fields=names, widgets=_widgets(Person, names))
    return form_class(data, instance=person, custom=custom)


# --- contact points ---


def contact_form(subject: Subject, kind: Kind, instance: Any, data: Any = None) -> forms.ModelForm | None:
    names = editable(subject, kind.key, kind.fields)
    if not names:
        return None
    form = modelform_factory(kind.model, fields=names, widgets=_widgets(kind.model, names))(data, instance=instance)
    if "type" in form.fields:
        types = ContactType.objects.filter(kind=kind.model.KIND)
        current = instance.type_id if instance.pk else None
        form.fields["type"].queryset = types.filter(models.Q(active=True) | models.Q(pk=current))
        form.fields["type"].empty_label = None
    return form


def can_add(subject: Subject, kind: Kind) -> bool:
    return all(can_edit(subject, kind.key, key) for key in kind.required)
