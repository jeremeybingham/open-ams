# SPDX-License-Identifier: AGPL-3.0-or-later
"""The two menus (D-0186), empty: editors fill them in the staff shell. An empty main menu shows the home page's pages
marked "show in menus"."""

from django.db import migrations


def create_menus(apps, schema_editor):
    Menu = apps.get_model("website", "Menu")
    for location in ("main", "footer"):
        Menu.objects.get_or_create(location=location)


class Migration(migrations.Migration):
    dependencies = [("website", "0003_pages_menus_footer")]

    operations = [migrations.RunPython(create_menus, migrations.RunPython.noop)]
