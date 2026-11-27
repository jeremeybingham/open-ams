# SPDX-License-Identifier: AGPL-3.0-or-later
"""Federation (D-0029, D-0134): parent and sibling associations are organizations of kind "association", linked by
``parent`` (national, state, local). ``OPEN_AMS_ASSOCIATION`` names the one that is this install (D-0012)."""

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

from open_ams.people.models import Organization


def this_association() -> Organization | None:
    """The association this install serves, or ``None`` while ``OPEN_AMS_ASSOCIATION`` is not set.

    Raises ``ImproperlyConfigured`` when the setting names no organization, or one that is not an association.
    """
    if settings.ASSOCIATION_UUID is None:
        return None
    try:
        organization = Organization.objects.get(uuid=settings.ASSOCIATION_UUID)
    except Organization.DoesNotExist:
        raise ImproperlyConfigured("OPEN_AMS_ASSOCIATION names no organization") from None
    if organization.kind != Organization.Kind.ASSOCIATION:
        raise ImproperlyConfigured("OPEN_AMS_ASSOCIATION names an organization that is not an association")
    return organization


def federation(association: Organization) -> list[Organization]:
    """The association and the associations above it, nearest first (local, state, national)."""
    chain, seen = [], set()
    while association is not None and association.pk not in seen:
        chain.append(association)
        seen.add(association.pk)
        association = association.parent
    return chain
