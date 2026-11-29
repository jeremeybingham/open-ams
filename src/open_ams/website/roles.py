# SPDX-License-Identifier: AGPL-3.0-or-later
"""Page and media rights of the starter roles that edit the website (#130), installed after every ``migrate``.

Wagtail keeps page rights on a page (``GroupPagePermission``) and image and document rights on a collection
(``GroupCollectionPermission``), not as plain permissions of a group, so ``grant()`` cannot carry them. They are
given on the root page and the root collection, so they cover the whole site. Like the starter roles' own grants
(``open_ams.permissions.roles``), each is added once and recorded on the role's ``StarterRoleInstall``; one the
association takes away is not added back.
"""

from typing import Any

from django.contrib.auth.models import Permission
from django.db import transaction

PAGE_RIGHTS = ("add_page", "change_page", "publish_page", "lock_page", "unlock_page")
COLLECTION_RIGHTS = (
    "wagtailimages.add_image",
    "wagtailimages.change_image",
    "wagtailimages.choose_image",
    "wagtaildocs.add_document",
    "wagtaildocs.change_document",
    "wagtaildocs.choose_document",
)
ROLES = ("executive", "website_editor")


def install_website_rights(using: str = "default") -> list[str]:
    from wagtail.models import Collection, GroupCollectionPermission, GroupPagePermission, Page

    from open_ams.permissions.models import Role, StarterRoleInstall

    changed: list[str] = []
    root_page = Page.objects.using(using).filter(depth=1).first()
    root_collection = Collection.objects.using(using).filter(depth=1).first()
    if root_page is None or root_collection is None:
        return changed
    with transaction.atomic(using=using):
        for key in ROLES:
            install = StarterRoleInstall.objects.using(using).filter(key=key).first()
            role = Role.objects.using(using).filter(starter=key).select_related("group").first()
            if install is None or role is None:
                continue  # the role is installed on this migrate's signal; its rights come with the next app's
            added = []
            for codename in PAGE_RIGHTS:
                marker = f"page:wagtailcore.{codename}"
                permission = _permission(f"wagtailcore.{codename}", using)
                if marker in install.granted or permission is None:
                    continue
                GroupPagePermission.objects.using(using).get_or_create(
                    group=role.group, page=root_page, permission=permission
                )
                added.append(marker)
            for name in COLLECTION_RIGHTS:
                marker = f"collection:{name}"
                permission = _permission(name, using)
                if marker in install.granted or permission is None:
                    continue
                GroupCollectionPermission.objects.using(using).get_or_create(
                    group=role.group, collection=root_collection, permission=permission
                )
                added.append(marker)
            if added:
                install.granted = sorted({*install.granted, *added})
                install.save(update_fields=["granted"])
                changed.append(f"granted {key}: {', '.join(added)}")
    return changed


def _permission(name: str, using: str) -> Permission | None:
    app_label, _, codename = name.partition(".")
    return Permission.objects.using(using).filter(content_type__app_label=app_label, codename=codename).first()


def on_post_migrate(sender: Any, using: str = "default", **kwargs: Any) -> None:
    install_website_rights(using=using)
