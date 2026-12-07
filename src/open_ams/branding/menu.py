# SPDX-License-Identifier: AGPL-3.0-or-later
"""The staff sidebar's shape (#158): member work, documents and the website each in a submenu, short labels and one
icon per item.

Each module still registers its own menu item and decides who sees it (``is_shown``); this hook only regroups what is
left for the request, by item name. A group with nothing visible is left out, and the website group is left out while
the website is off (D-0185): the page explorer, menus, images, files and forms are only about the website. Items not
named here stay at the top level as their module registered them."""

import copy
from dataclasses import dataclass

from django.conf import settings
from django.utils.functional import Promise
from django.utils.translation import gettext_lazy as _
from wagtail.admin.menu import Menu, MenuItem, SubmenuMenuItem


@dataclass(frozen=True)
class Entry:
    name: str  # the registered item's ``name``
    label: Promise
    icon: str


@dataclass(frozen=True)
class Group:
    name: str
    label: Promise
    icon: str
    order: int
    entries: tuple[Entry, ...]
    website: bool = False  # shown only while the website is on


GROUPS = (
    Group(
        "members-menu",
        _("Members"),
        "user",
        210,
        (
            Entry("membership-applications", _("Applications"), "form"),
            Entry("membership-batches", _("Batches"), "tasks"),
            Entry("saved-lists", _("Saved lists"), "list-ul"),
            Entry("groups", _("Groups"), "pick"),
            Entry("duplicates", _("Duplicates"), "resubmit"),
            Entry("imports", _("Imports"), "upload"),
        ),
    ),
    Group(
        "documents-menu",
        _("Documents"),
        "doc-full",
        220,
        (
            Entry("document-batches", _("Batches"), "copy"),
            Entry("bill-run-prototype", _("Bill run (mock)"), "decimal"),
        ),
    ),
    Group(
        "website-menu",
        _("Website"),
        "globe",
        300,
        (
            Entry("explorer", _("Pages"), "folder-open-inverse"),
            Entry("website-menus", _("Menus"), "list-ol"),
            Entry("images", _("Images"), "image"),
            Entry("documents", _("Files"), "doc-empty"),
            Entry("forms", _("Forms"), "clipboard-list"),
            Entry("snippets", _("Snippets"), "snippet"),
        ),
        website=True,
    ),
)
TOP_LEVEL = {
    "needs-attention": "warning",
    "tasks": "clipboard-list",
    "people": "group",
    "organizations": "site",
    "reports": "table",
}
# Wagtail's own "Reports" submenu (site history; page reports while the website is on) would sit beside ours under
# the same label and name: it becomes "Activity".
WAGTAIL_REPORTS = ("activity", _("Activity"), "history")


class _Shown(Menu):
    """A submenu of items already checked for this request: ``is_shown`` is not asked twice."""

    def menu_items_for_request(self, request) -> list:
        return list(self.initial_menu_items)


def _relabelled(item: MenuItem, label: Promise, icon: str, order: int, name: str = "") -> MenuItem:
    if type(item).__name__ == "ExplorerMenuItem":
        # In a submenu the page explorer is a plain link to its root: the slide-out explorer is a top-level widget.
        return MenuItem(label, item.url, name=item.name, icon_name=icon, order=order)
    item = copy.copy(item)  # the registered items are shared by every request
    item.label, item.icon_name, item.order, item.name = label, icon, order, name or item.name
    return item


def group(request, menu_items: list) -> None:
    by_name: dict[str, MenuItem] = {}
    kept: list[MenuItem] = []
    for item in menu_items:
        if item.name == "reports" and isinstance(item, SubmenuMenuItem):
            name, label, icon = WAGTAIL_REPORTS
            kept.append(_relabelled(item, label, icon, item.order, name))
        elif item.name in TOP_LEVEL:
            kept.append(_relabelled(item, item.label, TOP_LEVEL[item.name], item.order))
        else:
            by_name[item.name] = item
    for found in GROUPS:
        children = [
            _relabelled(by_name.pop(entry.name), entry.label, entry.icon, position)
            for position, entry in enumerate(found.entries)
            if entry.name in by_name
        ]
        if children and (settings.WEBSITE or not found.website):
            submenu = _Shown(items=children)
            kept.append(SubmenuMenuItem(found.label, submenu, name=found.name, icon_name=found.icon, order=found.order))
    menu_items[:] = kept + list(by_name.values())
