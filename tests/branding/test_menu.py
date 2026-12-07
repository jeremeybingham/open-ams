# SPDX-License-Identifier: AGPL-3.0-or-later
"""The staff sidebar's groups (#158): what each role sees, short labels, one icon per item, the website switch."""

import pytest
from django.contrib.auth.models import Group as Role
from django.test import RequestFactory, override_settings
from wagtail.admin.menu import admin_menu

from open_ams.accounts.models import User

pytestmark = pytest.mark.django_db

WAGTAIL_SUBMENUS = {"activity", "settings", "help"}  # Wagtail's own, left as they are apart from their top item


def sidebar(user: User, *, website: bool) -> dict[str, list[str] | None]:
    """Top-level labels, each with its submenu's labels (``None`` for a plain link), as the sidebar renders them."""
    request = RequestFactory().get("/admin/")
    request.user = user
    with override_settings(WEBSITE=website):
        items = admin_menu.render_component(request)
    shown = {}
    for item in items:
        children = getattr(item, "menu_items", None)
        shown[str(item.label)] = None if children is None else [str(child.label) for child in children]
    return shown


def icons(user: User) -> list[str]:
    request = RequestFactory().get("/admin/")
    request.user = user
    with override_settings(WEBSITE=True):
        items = admin_menu.render_component(request)
    found = []
    for item in items:
        found.append(item.icon_name)
        if item.name not in WAGTAIL_SUBMENUS:
            found += [child.icon_name for child in getattr(item, "menu_items", [])]
    return found


def role_user(starter: str) -> User:
    user = User.objects.create_user(f"{starter}@example.org", password="a long passphrase here", is_staff=True)
    user.groups.add(Role.objects.get(role__starter=starter))
    return User.objects.get(pk=user.pk)


@pytest.fixture
def superuser():
    return User.objects.create_superuser("staff@example.org", password="a long passphrase here")


def test_a_superuser_sees_the_groups_in_order(superuser):
    shown = sidebar(superuser, website=True)
    assert list(shown) == [
        "Needs attention",
        "People",
        "Organizations",
        "Tasks",
        "Members",
        "Documents",
        "Reports",
        "Website",
        "Activity",
        "Settings",
        "Help",
    ]
    assert shown["Members"] == ["Applications", "Batches", "Saved lists", "Groups", "Duplicates", "Imports"]
    assert shown["Documents"] == ["Batches", "Bill run (mock)"]
    assert shown["Website"] == ["Pages", "Menus", "Images", "Files"]  # Forms only once a form page exists
    assert shown["Reports"] is None


def test_the_website_group_hides_while_the_website_is_off(superuser):
    shown = sidebar(superuser, website=False)
    assert "Website" not in shown
    nested = {label for children in shown.values() if children for label in children}
    assert not {"Pages", "Menus", "Images", "Files", "Forms"} & (nested | set(shown))
    assert "Members" in shown and "Documents" in shown


def test_every_item_has_its_own_icon(superuser):
    found = icons(superuser)
    assert len(found) == len(set(found)), found


def test_labels_fit_the_sidebar(superuser):
    for label, children in sidebar(superuser, website=True).items():
        for text in [label, *(children or [] if label not in {"Activity", "Settings", "Help"} else [])]:
            assert len(text) <= 17, text  # "Membership applic…" was cut after 17 (#158)


def test_a_membership_user_sees_member_work_and_no_website():
    shown = sidebar(role_user("membership"), website=True)
    assert shown["People"] is None
    assert shown["Members"] == ["Applications", "Batches", "Saved lists", "Groups", "Duplicates", "Imports"]
    assert shown["Documents"] == ["Batches"]  # the bill run prototype is for superusers only
    assert "Website" not in shown


def test_a_website_editor_sees_the_website_group_only():
    editor = role_user("website_editor")
    shown = sidebar(editor, website=True)
    assert shown["Website"] == ["Pages", "Menus", "Images", "Files"]
    assert not {"People", "Members", "Documents", "Reports"} & set(shown)
    assert "Website" not in sidebar(editor, website=False)


def test_the_registered_items_are_not_changed(superuser):
    request = RequestFactory().get("/admin/")
    request.user = superuser
    sidebar(superuser, website=True)
    labels = {item.name: str(item.label) for item in admin_menu.registered_menu_items}
    assert labels["membership-applications"] == "Membership applications"
    assert labels["document-batches"] == "Document batches"
