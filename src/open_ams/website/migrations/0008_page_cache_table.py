# SPDX-License-Identifier: AGPL-3.0-or-later
"""The page cache's table (settings.CACHES["pages"], #132). A migration, so an upgrade needs no manual step (D-0098);
``createcachetable`` makes every missing cache table, so it also makes this one."""

from django.core.management import call_command
from django.db import migrations


def create_cache_table(apps, schema_editor) -> None:
    call_command("createcachetable", database=schema_editor.connection.alias, verbosity=0)


def drop_cache_table(apps, schema_editor) -> None:
    schema_editor.execute("DROP TABLE IF EXISTS open_ams_page_cache")


class Migration(migrations.Migration):
    dependencies = [("website", "0007_formpage_formfield"), ("accounts", "0002_cache_table")]

    operations = [migrations.RunPython(create_cache_table, drop_cache_table)]
