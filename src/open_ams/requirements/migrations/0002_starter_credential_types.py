# SPDX-License-Identifier: AGPL-3.0-or-later
"""The starter credential types (D-0042), one of each kind, labelled in the association's language. Staff may
rename, reorder or retire them and add their own; layers add theirs by data migration."""

from django.conf import settings
from django.db import migrations
from django.utils import translation
from django.utils.translation import gettext_lazy as _

TYPES = (
    ("license", _("Professional license"), "license"),
    ("designation", _("Designation"), "designation"),
    ("certification", _("Certification"), "certification"),
)


def add(apps, schema_editor):
    CredentialType = apps.get_model("requirements", "CredentialType")
    with translation.override(settings.LANGUAGE_CODE):
        for order, (code, label, kind) in enumerate(TYPES):
            CredentialType.objects.get_or_create(
                code=code, defaults={"label": str(label), "kind": kind, "order": order}
            )


class Migration(migrations.Migration):
    dependencies = [("requirements", "0001_initial")]

    operations = [migrations.RunPython(add, migrations.RunPython.noop)]
