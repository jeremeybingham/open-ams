# SPDX-License-Identifier: AGPL-3.0-or-later
"""The setup screen's form (D-0206): the association's details, then the first staff account when one is needed.
A detail the environment sets is shown, disabled, with its value; the service never writes it from the form."""

from typing import Any

from django import forms
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _

from open_ams.people.federation import DETAILS

LABELS = {
    "name": _("Association name"),
    "email": _("Email address"),
    "phone": _("Phone"),
    "website": _("Website"),
    "address_line1": _("Address line 1"),
    "address_line2": _("Address line 2"),
    "address_city": _("City or town"),
    "address_region": _("State, province or region"),
    "address_postal_code": _("Postal code"),
    "address_country": _("Country (two-letter code, such as US)"),
}
AUTOCOMPLETE = {
    "name": "organization",
    "email": "email",
    "phone": "tel",
    "website": "url",
    "address_line1": "address-line1",
    "address_line2": "address-line2",
    "address_city": "address-level2",
    "address_region": "address-level1",
    "address_postal_code": "postal-code",
    "address_country": "country",
    "staff_email": "email",
    "staff_given_name": "given-name",
    "staff_family_name": "family-name",
}


class SetupForm(forms.Form):
    staff_email = forms.EmailField(label=_("Your email address"), help_text=_("It is your login."))
    staff_given_name = forms.CharField(label=_("Given name"), max_length=150)
    staff_family_name = forms.CharField(label=_("Family name"), max_length=150)
    password1 = forms.CharField(
        label=_("Password"),
        required=False,
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
        help_text=_("Leave it blank to sign in with a code sent to your email address (email must be set up)."),
    )
    password2 = forms.CharField(
        label=_("Password again"),
        required=False,
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )

    def __init__(self, *args: Any, initial: dict, locked: dict, ask_staff: bool, **kwargs: Any) -> None:
        super().__init__(*args, initial=initial, **kwargs)
        self.locked = locked
        self.ask_staff = ask_staff
        association = {}
        for key in DETAILS:
            field: forms.Field
            if key == "email":
                field = forms.EmailField(label=LABELS[key], required=False)
            elif key == "website":
                field = forms.URLField(label=LABELS[key], required=False, assume_scheme="https")
            elif key == "address_country":
                field = forms.CharField(label=LABELS[key], required=False, min_length=2, max_length=2)
            else:
                field = forms.CharField(label=LABELS[key], required=key == "name", max_length=300)
            if key in locked:
                field.disabled = True
                field.required = False
                field.initial = locked[key]
                field.help_text = _("Set in the server's environment; change it there.")
            association[key] = field
        staff = {name: self.fields.pop(name) for name in list(self.fields)}
        self.fields.update(association)
        if ask_staff:
            self.fields.update(staff)
        for name, field in self.fields.items():
            if name in AUTOCOMPLETE:
                field.widget.attrs.setdefault("autocomplete", AUTOCOMPLETE[name])

    def association_fields(self) -> list[forms.BoundField]:
        return [self[key] for key in DETAILS]

    def staff_fields(self) -> list[forms.BoundField]:
        return [self[name] for name in self.fields if name not in DETAILS]

    def clean(self) -> dict:
        data = super().clean()
        if not self.ask_staff:
            return data
        first, second = data.get("password1", ""), data.get("password2", "")
        if first or second:
            if first != second:
                self.add_error("password2", _("The two passwords are not the same."))
            else:
                try:
                    validate_password(first)
                except ValidationError as error:
                    self.add_error("password1", error)
        return data

    def association_values(self) -> dict[str, str]:
        return {key: self.cleaned_data.get(key) or "" for key in DETAILS if key not in self.locked}

    def staff_values(self) -> dict[str, str] | None:
        if not self.ask_staff:
            return None
        return {
            "email": self.cleaned_data["staff_email"],
            "given_name": self.cleaned_data["staff_given_name"],
            "family_name": self.cleaned_data["staff_family_name"],
        }
