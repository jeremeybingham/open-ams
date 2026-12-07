# SPDX-License-Identifier: AGPL-3.0-or-later
"""Forms for a person's or an organization's details, custom fields and contact points, built from the field policy
(D-0106): only fields the subject may edit go into a form. The member portal and the staff screens both use them, and
both save through ``open_ams.people.edit`` (#181), which checks everything again.

The field names are catalogue field keys of the people module (``open_ams/people/catalogue.py``); each is also the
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
from open_ams.people import edit
from open_ams.people.models import Address, ContactType, EmailAddress, Organization, Person, Phone
from open_ams.permissions import Access, Subject, can_edit, can_see, scoped

DETAILS = edit.PERSON_FIELDS

# The catalogue source and the fields of each record's details form.
RECORDS: dict[type[models.Model], tuple[str, tuple[str, ...]]] = {
    Person: ("people", edit.PERSON_FIELDS),
    Organization: ("organizations", edit.ORGANIZATION_FIELDS),
}
# A field edited under another field's rule: an organization's parent goes with its kind.
ALIASES = {"parent": "kind"}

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
    """One kind of contact point. ``key`` is the catalogue source, the related name on the owner and the URL part."""

    key: str
    model: type[models.Model]
    related: str
    label: str | Promise
    titles: tuple[str | Promise, str | Promise, str | Promise]  # add, edit, remove (whole phrases, for translators)
    fields: tuple[str, ...]
    main: str  # the section shows only when the subject may see this field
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


def _kind(model: type[models.Model], label: Any, titles: Any, main: str) -> Kind:
    key, fields, required = edit.CONTACT_KINDS[model]
    return Kind(key, model, key, label, titles, fields, main, required)


KINDS = {
    kind.key: kind
    for kind in (
        _kind(
            EmailAddress,
            _("Email addresses"),
            (_("Add an email address"), _("Edit an email address"), _("Remove an email address")),
            "email",
        ),
        _kind(Phone, _("Phones"), (_("Add a phone"), _("Edit a phone"), _("Remove a phone")), "number"),
        _kind(Address, _("Addresses"), (_("Add an address"), _("Edit an address"), _("Remove an address")), "line1"),
    )
}


def editable(subject: Subject, source: str, keys: tuple[str, ...]) -> list[str]:
    return [key for key in keys if can_edit(subject, source, ALIASES.get(key, key))]


def visible(subject: Subject, source: str, keys: tuple[str, ...]) -> list[str]:
    return [key for key in keys if can_see(subject, source, ALIASES.get(key, key))]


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


def custom_errors(form: forms.Form, error: ValidationError, prefix: str = "custom") -> None:
    """Put a service's or ``validate_custom``'s errors on the form: ``custom`` messages read ``key: text``."""
    if not hasattr(error, "error_dict"):
        form.add_error(None, error)
        return
    for field, messages in error.message_dict.items():
        for message in messages:
            if field == "custom":
                key, _sep, text = message.partition(": ")
                name = f"{prefix}__{key}"
                form.add_error(name if name in form.fields else None, text or message)
            else:
                form.add_error(field if field in form.fields else None, message)


# --- details and custom fields ---


class DetailsForm(forms.ModelForm):
    """The record fields the subject may edit, then the custom fields they may edit (``custom__<key>``)."""

    def __init__(self, *args: Any, custom: list[Any] = (), **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.custom_definitions = list(custom)
        for definition in self.custom_definitions:
            name = f"custom__{definition.key}"
            self.fields[name] = custom_form_field(definition)
            value = self.instance.custom.get(definition.key)
            if isinstance(value, bool):
                self.initial[name] = "yes" if value else "no"
            elif value is not None:
                self.initial[name] = value

    def clean(self) -> dict[str, Any]:
        cleaned = super().clean()
        values = dict(self.instance.custom)
        for key, value in self.custom_values().items():
            if value in (None, ""):
                values.pop(key, None)
            else:
                values[key] = value.isoformat() if isinstance(value, datetime.date) else value
        try:
            validate_custom(type(self.instance), values)
        except ValidationError as error:
            custom_errors(self, error)
        return cleaned

    def values(self) -> dict[str, Any]:
        return {name: self.cleaned_data[name] for name in self._meta.fields}

    def custom_values(self) -> dict[str, Any]:
        """The custom fields that cleaned (one with an error of its own is left out)."""
        names = ((d.key, f"custom__{d.key}") for d in self.custom_definitions)
        return {key: self.cleaned_data[name] for key, name in names if name in self.cleaned_data}


def custom_form_field(definition: Any) -> forms.Field:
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


def custom_fields(subject: Subject, model: type[models.Model] = Person) -> list[tuple[Any, Access]]:
    """The custom fields of ``model`` the subject may see, with their access; inactive ones are shown, never edited."""
    fields = []
    for definition in definitions_for(model):
        access = custom_field_access(subject, definition)
        if access >= Access.VIEW:
            fields.append((definition, access if definition.active else Access.VIEW))
    return fields


def details_form(subject: Subject, record: Person | Organization, data: Any = None) -> DetailsForm | None:
    """The details form for a person or an organization (a new, unsaved one to add it), or None when the subject may
    edit nothing on it."""
    model = type(record)
    source, keys = RECORDS[model]
    names = editable(subject, source, keys)
    custom = [definition for definition, access in custom_fields(subject, model) if access >= Access.EDIT]
    if not names and not custom:
        return None
    form = modelform_factory(model, form=DetailsForm, fields=names, widgets=_widgets(model, names))(
        data, instance=record, custom=custom
    )
    if "parent" in form.fields:
        others = Organization.objects.exclude(pk=record.pk) if record.pk else Organization.objects.all()
        form.fields["parent"].queryset = scoped(subject, "organizations", others).order_by("name")
    return form


def save_details(form: DetailsForm, by: Subject) -> Person | Organization | None:
    """Add or change the record through the service; None when it refused (the errors are on the form)."""
    record = form.instance
    model = type(record)
    try:
        if record.pk:
            update = edit.update_person if model is Person else edit.update_organization
            return update(record, by=by, values=form.values(), custom=form.custom_values())
        create = edit.create_person if model is Person else edit.create_organization
        return create(by=by, values=form.values(), custom=form.custom_values())
    except ValidationError as error:
        custom_errors(form, error)
        return None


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


def save_contact(form: forms.ModelForm, by: Subject) -> Any:
    """Add or change the form's contact point through the service; None when it refused (errors on the form)."""
    row = form.instance
    values = {name: form.cleaned_data[name] for name in form._meta.fields}
    try:
        if row.pk:
            return edit.update_contact(row, by=by, values=values)
        owner = row.person if row.person_id else row.organization
        return edit.add_contact(owner, type(row), by=by, values=values)
    except ValidationError as error:
        custom_errors(form, error)
        return None


def can_add(subject: Subject, kind: Kind) -> bool:
    return all(can_edit(subject, kind.key, key) for key in kind.required)
