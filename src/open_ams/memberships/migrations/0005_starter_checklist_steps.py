# SPDX-License-Identifier: AGPL-3.0-or-later
"""The starter application checklist steps (D-0038), labelled in the association's language. Staff may rename,
reorder or retire them and add their own."""

from django.conf import settings
from django.db import migrations
from django.utils import translation
from django.utils.translation import gettext_lazy as _

STEPS = (
    ("orientation", _("Orientation attended")),
    ("board_approval", _("Board approval")),
    ("documents", _("Documents received")),
)


def add(apps, schema_editor):
    ChecklistStep = apps.get_model("memberships", "ChecklistStep")
    with translation.override(settings.LANGUAGE_CODE):
        for order, (code, label) in enumerate(STEPS):
            ChecklistStep.objects.get_or_create(code=code, defaults={"label": str(label), "order": order})


class Migration(migrations.Migration):
    dependencies = [("memberships", "0004_applications")]

    operations = [migrations.RunPython(add, migrations.RunPython.noop)]
