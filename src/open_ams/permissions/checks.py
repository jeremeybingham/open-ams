# SPDX-License-Identifier: AGPL-3.0-or-later
"""A system check of the permission registrations: every permission named exists, every rule and scope fits the
catalogue (``permissions.E001``)."""

from typing import Any

from django.apps import apps
from django.core import checks

from open_ams.permissions.core import PermissionService
from open_ams.reporting import CatalogueError


def known_permissions() -> set[str]:
    """Every Django permission the installed models declare, without asking the database."""
    found: set[str] = set()
    for model in apps.get_models():
        opts = model._meta
        found.update(f"{opts.app_label}.{action}_{opts.model_name}" for action in opts.default_permissions)
        found.update(f"{opts.app_label}.{codename}" for codename, _ in opts.permissions)
    return found


def problems(service: PermissionService) -> list[str]:
    known = known_permissions()
    found: list[str] = []
    catalogue = service.catalogue
    for source in catalogue.sources():
        for name in {source.permission, *(f.permission for f in source.fields)} - {""}:
            if name not in known:
                found.append(f"catalogue source {source.key!r} names an unknown permission {name!r}")
    for (source_key, field_key), rule in service.rules.items():
        try:
            catalogue.resolve(source_key, field_key)
        except CatalogueError as error:
            found.append(f"field rule {source_key}.{field_key}: {error}")
            continue
        for name in (rule.see_permission, rule.edit_permission):
            if name and name not in known:
                found.append(f"field rule {source_key}.{field_key} names an unknown permission {name!r}")
    for scope in service.scopes.values():
        try:
            catalogue.source(scope.source)
        except CatalogueError as error:
            found.append(f"scope {scope.key!r}: {error}")
    for key, names in service.grants.items():
        for name in sorted(names - known):
            found.append(f"starter role {key!r} is granted an unknown permission {name!r}")
    return found


@checks.register()
def check_permissions(app_configs: Any = None, **kwargs: Any) -> list[checks.CheckMessage]:
    from open_ams.permissions import service

    return [checks.Error(text, id="permissions.E001") for text in problems(service)]
