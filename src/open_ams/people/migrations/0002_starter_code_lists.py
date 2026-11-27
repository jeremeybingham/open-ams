# SPDX-License-Identifier: AGPL-3.0-or-later
"""The starter entries of the people code lists (D-0033), labelled in the association's language. Staff may rename,
reorder or retire them; layers add their own by data migration."""

from django.conf import settings
from django.db import migrations
from django.utils import translation
from django.utils.translation import gettext_lazy as _

ROLES = (
    ("employee", _("Employee")),
    ("owner", _("Owner")),
    ("principal", _("Principal")),
    ("office_manager", _("Office manager")),
    ("contact", _("Contact")),
)

CONTACT_TYPES = {
    "email": (("home", _("Home")), ("business", _("Business")), ("other", _("Other"))),
    "phone": (
        ("mobile", _("Mobile")),
        ("home", _("Home")),
        ("business", _("Business")),
        ("fax", _("Fax")),
        ("other", _("Other")),
    ),
    "address": (
        ("home", _("Home")),
        ("business", _("Business")),
        ("mailing", _("Mailing")),
        ("other", _("Other")),
    ),
}


def add(apps, schema_editor):
    RelationshipRole = apps.get_model("people", "RelationshipRole")
    ContactType = apps.get_model("people", "ContactType")
    with translation.override(settings.LANGUAGE_CODE):
        for order, (code, label) in enumerate(ROLES):
            RelationshipRole.objects.get_or_create(code=code, defaults={"label": str(label), "order": order})
        for kind, entries in CONTACT_TYPES.items():
            for order, (code, label) in enumerate(entries):
                ContactType.objects.get_or_create(kind=kind, code=code, defaults={"label": str(label), "order": order})


class Migration(migrations.Migration):
    dependencies = [("people", "0001_initial")]

    operations = [migrations.RunPython(add, migrations.RunPython.noop)]
