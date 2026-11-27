# SPDX-License-Identifier: AGPL-3.0-or-later
"""The starter entries of the group code lists (D-0033, D-0134), labelled in the association's language. Staff may
rename, reorder or retire them; layers add their own by data migration."""

from django.conf import settings
from django.db import migrations
from django.utils import translation
from django.utils.translation import gettext_lazy as _

GROUP_TYPES = (
    ("board", _("Board")),
    ("committee", _("Committee")),
    ("task_force", _("Task force")),
    ("chapter", _("Chapter")),
    ("interest_group", _("Interest group")),
)

POSITIONS = (
    ("chair", _("Chair")),
    ("vice_chair", _("Vice chair")),
    ("secretary", _("Secretary")),
    ("treasurer", _("Treasurer")),
    ("member", _("Member")),
    ("staff_liaison", _("Staff liaison")),
)


def add(apps, schema_editor):
    with translation.override(settings.LANGUAGE_CODE):
        for name, entries in (("GroupType", GROUP_TYPES), ("Position", POSITIONS)):
            model = apps.get_model("groups", name)
            for order, (code, label) in enumerate(entries):
                model.objects.get_or_create(code=code, defaults={"label": str(label), "order": order})


class Migration(migrations.Migration):
    dependencies = [("groups", "0001_initial")]

    operations = [migrations.RunPython(add, migrations.RunPython.noop)]
