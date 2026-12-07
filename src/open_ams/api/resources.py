# SPDX-License-Identifier: AGPL-3.0-or-later
"""API resources (D-0107, D-0172): what a client's access is given on, and the permissions each level brings.

A token holds a level per resource (``{"people": "read"}``). The level grants the resource's permissions to the
client's subject (``api_client(...)``); the field policy and record scopes then apply as for anyone else. A layer
adds its resources from its ``AppConfig.ready``::

    from open_ams.api.resources import ApiResource, register_resource

    register_resource(ApiResource("offices", _("Offices"), read=("realtor.view_office",)))

``write`` is empty until the resource has a write endpoint; the staff screen only offers the levels a resource has.
"""

from dataclasses import dataclass

from django.utils.functional import Promise
from django.utils.translation import gettext_lazy as _

READ = "read"
WRITE = "write"
LEVEL_LABELS = {READ: _("Read"), WRITE: _("Read and write")}


class ResourceError(Exception):
    """A registration or an access value that does not fit."""


@dataclass(frozen=True)
class ApiResource:
    key: str
    label: str | Promise
    read: tuple[str, ...]
    write: tuple[str, ...] = ()

    def levels(self) -> tuple[str, ...]:
        return (READ, WRITE) if self.write else (READ,)

    def permissions(self, level: str) -> set[str]:
        if level == READ:
            return set(self.read)
        if level == WRITE and self.write:
            return set(self.read) | set(self.write)
        raise ResourceError(f"Resource {self.key!r} has no level {level!r}")


_resources: dict[str, ApiResource] = {}


def register_resource(*resources: ApiResource) -> None:
    for resource in resources:
        if resource.key in _resources:
            raise ResourceError(f"API resource {resource.key!r} is registered twice")
        _resources[resource.key] = resource


def resources() -> list[ApiResource]:
    return list(_resources.values())


def resource(key: str) -> ApiResource | None:
    return _resources.get(key)


def permissions_for(access: dict) -> set[str]:
    """The permissions a client's access gives. Resources no longer registered, and unknown levels, give nothing."""
    found: set[str] = set()
    for key, level in (access or {}).items():
        item = _resources.get(key)
        if item is not None and level in item.levels():
            found |= item.permissions(level)
    return found


def allows(access: dict, key: str, level: str = READ) -> bool:
    """Whether the access reaches ``level`` on a resource (write includes read)."""
    item = _resources.get(key)
    given = (access or {}).get(key)
    if item is None or given not in item.levels():
        return False
    return given == WRITE or level == READ


_CONTACT_MODELS = ("emailaddress", "phone", "address")

register_resource(
    ApiResource(
        "people",
        _("People"),
        read=(
            "people.view_person",
            "people.view_organization",
            "people.view_emailaddress",
            "people.view_phone",
            "people.view_address",
        ),
        # Add and change people, organizations and their contact points; remove contact points (#181, D-0198).
        write=(
            "people.add_person",
            "people.change_person",
            "people.add_organization",
            "people.change_organization",
            *(f"people.{action}_{model}" for action in ("add", "change", "delete") for model in _CONTACT_MODELS),
            # Invite a person to the portal (#183).
            "accounts.add_invitation",
        ),
    ),
    ApiResource(
        "memberships",
        _("Memberships"),
        read=("memberships.view_membership", "memberships.view_membershiptype", "memberships.view_membershipterm"),
        # Add memberships and terms, correct a term (#182, D-0200); status moves stay with staff (D-0036).
        write=(
            "memberships.add_membership",
            "memberships.change_membership",
            "memberships.add_membershipterm",
            "memberships.change_membershipterm",
            # Start or submit an application for a person (#183).
            "memberships.add_application",
        ),
    ),
    ApiResource(
        "groups",
        _("Groups"),
        read=(
            "groups.view_group",
            "groups.view_groupmembership",
            "groups.view_grouptype",
            "groups.view_position",
            "people.view_person",  # the people in a roster are named by UUID
        ),
        # Add and change groups, add people to them and correct or end terms (#186, D-0204). Terms are never deleted.
        write=(
            "groups.add_group",
            "groups.change_group",
            "groups.add_groupmembership",
            "groups.change_groupmembership",
        ),
    ),
    # The member directory (D-0193): what members see in it, through its own reader; no staff permission needed.
    ApiResource("directory", _("Member directory"), read=()),
)
