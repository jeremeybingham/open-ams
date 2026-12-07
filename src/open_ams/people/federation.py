# SPDX-License-Identifier: AGPL-3.0-or-later
"""Federation (D-0029, D-0134): parent and sibling associations are organizations of kind "association", linked by
``parent`` (national, state, local). One of them is this install (D-0012): the one ``OPEN_AMS_ASSOCIATION`` names,
else the one the first-run setup stored (``ThisAssociation``, D-0206).

The association's details (name, website, preferred email address, phone and address) can also come from the
environment (``OPEN_AMS_ASSOCIATION_NAME`` and the rest, ``settings.ASSOCIATION_DETAILS``): those win, and
``apply_environment`` writes them at every ``migrate``. Every write goes through the people edit service.
"""

import logging
from collections.abc import Mapping
from typing import Any

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured, ValidationError
from django.db import transaction
from django.utils.translation import gettext as _

from open_ams.people import edit
from open_ams.people.models import (
    Address,
    ContactPoint,
    ContactType,
    EmailAddress,
    Organization,
    Phone,
    ThisAssociation,
)
from open_ams.permissions import SYNC_SUBJECT, Subject

log = logging.getLogger(__name__)

# The association's details, in form order. ``address_*`` keys map to the fields of its preferred address.
DETAILS = (
    "name",
    "email",
    "phone",
    "website",
    "address_line1",
    "address_line2",
    "address_city",
    "address_region",
    "address_postal_code",
    "address_country",
)
ADDRESS_FIELDS = {
    "address_line1": "line1",
    "address_line2": "line2",
    "address_city": "locality",
    "address_region": "region",
    "address_postal_code": "postal_code",
    "address_country": "country",
}


def this_association() -> Organization | None:
    """The association this install serves, or ``None`` until the first-run setup has set one.

    Raises ``ImproperlyConfigured`` when ``OPEN_AMS_ASSOCIATION`` names no organization, or one that is not an
    association.
    """
    if settings.ASSOCIATION_UUID is None:
        stored = ThisAssociation.objects.select_related("organization").first()
        return stored.organization if stored is not None else None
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


def environment_details() -> dict[str, str]:
    """The association's details set in the environment; they win over the database and the setup screen."""
    return dict(settings.ASSOCIATION_DETAILS)


def _preferred(rows: Any) -> ContactPoint | None:
    return rows.order_by("-is_preferred", "pk").first()


def details_of(association: Organization | None) -> dict[str, str]:
    """The association's current details, by ``DETAILS`` key (empty strings for what it lacks)."""
    found = dict.fromkeys(DETAILS, "")
    if association is None:
        return found
    found["name"], found["website"] = association.name, association.website
    if email := _preferred(association.email_addresses.all()):
        found["email"] = email.email
    if phone := _preferred(association.phones.all()):
        found["phone"] = phone.number
    if address := _preferred(association.addresses.all()):
        for key, field in ADDRESS_FIELDS.items():
            found[key] = getattr(address, field)
    return found


def business_type(model: type[ContactPoint]) -> ContactType | None:
    types = ContactType.objects.filter(kind=model.KIND, active=True)
    return types.filter(code="business").first() or types.order_by("order", "pk").first()


def _contact(association: Organization, model: type[ContactPoint], values: dict[str, Any], by: Subject) -> None:
    """Set the association's preferred row of ``model`` to ``values``, adding it when it has none."""
    if not any(values.values()):
        return
    row = _preferred(model.objects.filter(organization=association))
    if row is None:
        edit.add_contact(
            association, model, by=by, values={**values, "type": business_type(model), "is_preferred": True}
        )
        return
    changed = {name: value for name, value in values.items() if getattr(row, name) != value}
    if changed:
        edit.update_contact(row, by=by, values=changed)


def save_details(association: Organization | None, values: Mapping[str, str], *, by: Subject) -> Organization:
    """Write the given details (``DETAILS`` keys; empty contact details are left as they are) to ``association``, or
    add an association with them when it is ``None``. Raises ``ValidationError`` as the edit service does."""
    values = {key: (value or "").strip() for key, value in values.items() if key in DETAILS}
    if "address_country" in values:
        values["address_country"] = values["address_country"].upper()
    with transaction.atomic():
        record = {key: values[key] for key in ("name", "website") if key in values}
        if association is None:
            if not record.get("name"):
                raise ValidationError({"name": _("Enter the association's name.")})
            association = edit.create_organization(by=by, values={**record, "kind": Organization.Kind.ASSOCIATION})
        else:
            changed = {key: value for key, value in record.items() if getattr(association, key) != value}
            if changed.get("name") == "":
                raise ValidationError({"name": _("Enter the association's name.")})
            if changed:
                edit.update_organization(association, by=by, values=changed)
        if values.get("email"):
            _contact(association, EmailAddress, {"email": values["email"]}, by)
        if values.get("phone"):
            _contact(association, Phone, {"number": values["phone"]}, by)
        address = {field: values[key] for key, field in ADDRESS_FIELDS.items() if values.get(key)}
        if address and (address.get("line1") or association.addresses.exists()):
            _contact(association, Address, address, by)
    return association


def store(association: Organization) -> None:
    """Record ``association`` as this install's (``OPEN_AMS_ASSOCIATION`` still overrides it when set)."""
    if association.kind != Organization.Kind.ASSOCIATION:
        raise ValidationError(_("Only an organization of kind Association can be this install's association."))
    ThisAssociation.objects.update_or_create(pk=1, defaults={"organization": association})


def apply_environment() -> Organization | None:
    """Write the details set in the environment to this install's association, adding and storing it when there is
    none and the name is set. Run after every ``migrate``. Returns the association (or ``None``)."""
    details = environment_details()
    association = this_association()
    if not details or (association is None and not details.get("name")):
        return association
    with transaction.atomic():
        created = association is None
        association = save_details(association, details, by=SYNC_SUBJECT)
        if created:
            store(association)
            log.info("association added from the environment", extra={"fields": {"organization": association.pk}})
    return association


# What each kind of contact row holds among the details, for ``locked``.
_ROW_DETAILS = {
    EmailAddress: ("email",),
    Phone: ("phone",),
    Address: tuple(ADDRESS_FIELDS),
}


def locked(record: Organization | ContactPoint) -> set[str]:
    """The details of ``record`` that the environment sets, so staff and API clients may not change them: the name
    and website of this install's association, and its preferred row of a kind the environment sets."""
    details = environment_details()
    if not details:
        return set()
    association = record if isinstance(record, Organization) else getattr(record, "organization", None)
    if association is None or association.pk is None or association != this_association():
        return set()
    if isinstance(record, Organization):
        return {key for key in ("name", "website") if key in details}
    model = type(record)
    keys = {key for key in _ROW_DETAILS[model] if key in details}
    if keys and _preferred(model.objects.filter(organization=association)) == record:
        return keys
    return set()
