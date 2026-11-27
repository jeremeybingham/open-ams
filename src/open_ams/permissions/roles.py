# SPDX-License-Identifier: AGPL-3.0-or-later
"""Installing the starter roles as data (D-0106), run after every ``migrate``."""

from typing import Any

from django.conf import settings
from django.contrib.auth.models import Group, Permission
from django.db import transaction
from django.utils import translation

from open_ams.permissions.core import PermissionService


def install_starter_roles(service: PermissionService, *, using: str = "default") -> list[str]:
    """Create starter roles not installed before and add permissions granted since; returns what changed.

    A role's group is named from its label in the association's language. If a group of that name exists already
    (made by hand), it becomes the role. Permissions that do not exist yet in the database are left for the next
    run, so an app installed later still gets its grants.
    """
    from open_ams.permissions.models import Role, StarterRoleInstall

    changed: list[str] = []
    with transaction.atomic(using=using):
        for key, starter in service.starter_roles.items():
            wanted = service.grants.get(key, set())
            install = StarterRoleInstall.objects.using(using).filter(key=key).first()
            if install is None:
                with translation.override(settings.LANGUAGE_CODE):
                    name = str(starter.label)
                    description = str(starter.description)
                group, _ = Group.objects.using(using).get_or_create(name=name)
                Role.objects.using(using).get_or_create(
                    group=group, defaults={"description": description, "starter": key}
                )
                install = StarterRoleInstall.objects.using(using).create(key=key)
                changed.append(f"created role {key}")
            else:
                role = Role.objects.using(using).filter(starter=key).select_related("group").first()
                group = role.group if role is not None else None
            new = sorted(wanted - set(install.granted))
            found = _permissions(new, using)
            if group is not None and found:
                group.permissions.add(*found.values())
            if found:
                install.granted = sorted({*install.granted, *found})
                install.save(update_fields=["granted"])
                changed.append(f"granted {key}: {', '.join(sorted(found))}")
    return changed


def _permissions(names: list[str], using: str) -> dict[str, Permission]:
    found: dict[str, Permission] = {}
    for name in names:
        app_label, _, codename = name.partition(".")
        permission = (
            Permission.objects.using(using).filter(content_type__app_label=app_label, codename=codename).first()
        )
        if permission is not None:
            found[name] = permission
    return found


def on_post_migrate(sender: Any, using: str = "default", **kwargs: Any) -> None:
    from open_ams.permissions import service

    install_starter_roles(service, using=using)
