# SPDX-License-Identifier: AGPL-3.0-or-later
"""One site per install (D-0185): the home page and the default Site pointing at it.

Wagtail's own first migration makes a placeholder page ("Welcome to your new Wagtail site!") and a default Site on
it. When that page is still untouched it becomes the home page in place, keeping its id, Site and permissions;
otherwise a new home page is added under the root, and the default Site is made only when there is none. Runs on every
install, website on or off, so turning the website on later needs no migration.
"""

import uuid

from django.db import migrations

STEP_ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"  # treebeard's, as Wagtail's Page uses it (steplen 4)


def _next_child_path(Page, root) -> str:
    last = Page.objects.filter(depth=root.depth + 1, path__startswith=root.path).order_by("-path").first()
    if last is None:
        return root.path + "0001"
    number = 0
    for char in last.path[-4:]:
        number = number * 36 + STEP_ALPHABET.index(char)
    number += 1
    step = ""
    for _ in range(4):
        number, digit = divmod(number, 36)
        step = STEP_ALPHABET[digit] + step
    return root.path + step


def create_home_page(apps, schema_editor):
    ContentType = apps.get_model("contenttypes", "ContentType")
    Page = apps.get_model("wagtailcore", "Page")
    Site = apps.get_model("wagtailcore", "Site")
    HomePage = apps.get_model("website", "HomePage")

    if HomePage.objects.exists():
        return
    root = Page.objects.filter(depth=1).order_by("path").first()
    if root is None:  # no page tree at all (a flushed test database): nothing to hang a home page on
        return
    home_type, _ = ContentType.objects.get_or_create(app_label="website", model="homepage")
    placeholder = Page.objects.filter(
        depth=2,
        path__startswith=root.path,
        slug="home",
        numchild=0,
        content_type__app_label="wagtailcore",
        content_type__model="page",
        title="Welcome to your new Wagtail site!",
    ).first()

    if placeholder is not None:
        # The placeholder becomes the home page: a row in the child table, then the page's type and title.
        schema_editor.execute(
            f"INSERT INTO {schema_editor.quote_name(HomePage._meta.db_table)} (page_ptr_id) VALUES (%s)",
            [placeholder.pk],
        )
        Page.objects.filter(pk=placeholder.pk).update(content_type=home_type, title="Home", draft_title="Home")
        home_id = placeholder.pk
    else:
        slug = "home"
        if Page.objects.filter(depth=2, path__startswith=root.path, slug=slug).exists():
            slug = "website-home"
        home = HomePage.objects.create(
            title="Home",
            draft_title="Home",
            slug=slug,
            content_type=home_type,
            path=_next_child_path(Page, root),
            depth=2,
            numchild=0,
            url_path=f"/{slug}/",
            live=True,
            locale_id=root.locale_id,
            translation_key=uuid.uuid4(),
        )
        Page.objects.filter(pk=root.pk).update(numchild=root.numchild + 1)
        home_id = home.pk

    if not Site.objects.filter(is_default_site=True).exists():
        Site.objects.create(hostname="localhost", port=80, root_page_id=home_id, is_default_site=True)


class Migration(migrations.Migration):
    dependencies = [
        ("contenttypes", "0002_remove_content_type_name"),
        ("website", "0001_initial"),
    ]

    operations = [
        # Nothing to undo: rolling back the schema migration removes the home page's row, and the page stays a plain
        # Wagtail page.
        migrations.RunPython(create_home_page, migrations.RunPython.noop),
    ]
