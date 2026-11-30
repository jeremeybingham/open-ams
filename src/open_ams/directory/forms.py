# SPDX-License-Identifier: AGPL-3.0-or-later
"""The directory setting's form: the fields are picked from what the directory may offer (D-0193)."""

from django import forms
from wagtail.admin.forms import WagtailAdminModelForm


class DirectorySettingsForm(WagtailAdminModelForm):
    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        from open_ams.directory.service import offered

        choices = [(column.path, column.label) for column in offered()]
        for name in ("fields", "public_fields"):
            field = self.fields[name]
            self.fields[name] = forms.MultipleChoiceField(
                label=field.label,
                help_text=field.help_text,
                required=False,
                choices=choices,
                widget=forms.CheckboxSelectMultiple,
            )
