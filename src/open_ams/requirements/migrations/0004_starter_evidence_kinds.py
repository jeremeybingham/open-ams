# SPDX-License-Identifier: AGPL-3.0-or-later
"""The starter evidence kinds (D-0040, D-0166), labelled in the association's language. Staff may rename, reorder or
retire them and add their own; layers add theirs by data migration."""

from django.conf import settings
from django.db import migrations
from django.utils import translation
from django.utils.translation import gettext_lazy as _

KINDS = (
    ("course", _("Course")),
    ("continuing_education", _("Continuing education")),
    ("other", _("Other learning")),
)


def add(apps, schema_editor):
    EvidenceKind = apps.get_model("requirements", "EvidenceKind")
    with translation.override(settings.LANGUAGE_CODE):
        for order, (code, label) in enumerate(KINDS):
            EvidenceKind.objects.get_or_create(code=code, defaults={"label": str(label), "order": order})


class Migration(migrations.Migration):
    dependencies = [("requirements", "0003_evidence")]

    operations = [migrations.RunPython(add, migrations.RunPython.noop)]
