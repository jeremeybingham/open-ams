# SPDX-License-Identifier: AGPL-3.0-or-later
"""First-run setup (#198, D-0206): this install's association and the first staff account.

Either from the environment, at every ``migrate`` (``on_post_migrate``), or on the setup screen at ``/setup/``,
opened by a one-time link that ``migrate`` prints while setup is unfinished (``OPEN_AMS_SETUP_TOKEN`` fixes its
token for scripted installs). Details the environment sets win: they are written at every ``migrate`` and shown
locked on the screen. Setup is finished once there is an association and an active staff login with a role; then
the screen answers 404 and the details are changed on the association's organization page like any other.
"""

import hashlib
import hmac
import logging
import secrets
import sys
from collections.abc import Mapping
from typing import Any

from allauth.account.models import EmailAddress as LoginAddress
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _

from open_ams.accounts.models import User
from open_ams.people import edit, federation
from open_ams.people.models import EmailAddress, Person, RelationshipRole
from open_ams.permissions import SYNC_SUBJECT
from open_ams.permissions.models import Role
from open_ams.setup.models import SetupState

log = logging.getLogger(__name__)

# The starter role the first staff account gets: the one that runs the association.
FIRST_ROLE = "executive"


def state() -> SetupState:
    return SetupState.objects.get_or_create(pk=1)[0]


def is_finished() -> bool:
    return SetupState.objects.filter(pk=1, completed_at__isnull=False).exists()


def _ready_staff():
    return User.objects.filter(is_active=True, is_staff=True, groups__isnull=False).distinct()


def staff_ready() -> bool:
    """Whether an active staff login with a role exists (it can be given tasks and run the staff shell)."""
    return _ready_staff().exists()


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def new_token() -> str:
    """A fresh token for the setup link (the last one stops working), or the one ``OPEN_AMS_SETUP_TOKEN`` sets."""
    if settings.SETUP_TOKEN:
        return settings.SETUP_TOKEN
    token = secrets.token_urlsafe(24)
    row = state()
    row.token_hash, row.token_created_at = _hash(token), timezone.now()
    row.save(update_fields=["token_hash", "token_created_at"])
    return token


def token_ok(token: str) -> bool:
    if not token or is_finished():
        return False
    if settings.SETUP_TOKEN and hmac.compare_digest(token, settings.SETUP_TOKEN):
        return True
    row = SetupState.objects.filter(pk=1).first()
    return bool(row and row.token_hash and hmac.compare_digest(_hash(token), row.token_hash))


def setup_url(token: str) -> str:
    base = (settings.WAGTAILADMIN_BASE_URL or "").rstrip("/")
    return f"{base}{reverse('setup:start')}?token={token}"


def _starter_role() -> Role | None:
    return Role.objects.filter(starter=FIRST_ROLE).select_related("group").first()


def _link_employee(person: Person, association: Any) -> None:
    """Make a staff member's person record an employee of the association, unless it is linked to it already. The
    link is primary only when the person has no current primary organization (an upgraded install keeps its own)."""
    employee = RelationshipRole.objects.filter(code="employee").first()
    current = person.relationships.filter(end_date__isnull=True)
    if employee is not None and not current.filter(organization=association).exists():
        primary = not current.filter(is_primary=True).exists()
        edit.add_relationship(person, association, by=SYNC_SUBJECT, role=employee, is_primary=primary)


def first_staff(*, email: str, given_name: str, family_name: str, password: str | None = None) -> User:
    """Make the first staff account: a login (password, or none: it signs in by emailed code), its person record with
    that email address, the starter Executive role and a superuser flag. A login with that address already (made by
    ``createsuperuser``, say) is completed instead: names, person record and role."""
    email = email.strip()
    given_name, family_name = given_name.strip(), family_name.strip()
    if not (given_name and family_name):
        raise ValidationError(_("Enter the first staff member's given name and family name."))
    role = _starter_role()
    if role is None:
        raise ValidationError(_("The starter roles are not installed yet: run migrate first."))
    with transaction.atomic():
        user = User.objects.filter(email__iexact=email).first()
        if user is None:
            user = User.objects.create_superuser(email, password=password or None)
        elif password:
            user.set_password(password)
        user.is_staff = user.is_superuser = user.is_active = True
        user.first_name, user.last_name = given_name, family_name
        user.save()
        user.groups.add(role.group)
        LoginAddress.objects.update_or_create(
            user=user, email__iexact=email, defaults={"email": email, "verified": True, "primary": True}
        )
        person = Person.objects.filter(account=user).first()
        if person is None:
            person = edit.create_person(by=SYNC_SUBJECT, values={"given_name": given_name, "family_name": family_name})
            person.account = user
            person.save(update_fields=["account"])
        if not EmailAddress.objects.filter(person=person, email__iexact=email).exists():
            edit.add_contact(
                person,
                EmailAddress,
                by=SYNC_SUBJECT,
                values={"email": email, "type": federation.business_type(EmailAddress), "is_preferred": True},
            )
        association = federation.this_association()
        if association is not None:
            _link_employee(person, association)
    log.info("first staff account set up", extra={"fields": {"user": user.pk, "person": person.pk}})
    return user


def fill_footer(association: Any) -> None:
    """Copy the association's address, phone and email into the website footer, when the footer is still blank."""
    from open_ams.website.models import FooterSettings

    footer = FooterSettings.load()
    if footer.address or footer.phone or footer.email:
        return
    details = federation.details_of(association)
    city = " ".join(
        p for p in (details["address_city"], details["address_region"], details["address_postal_code"]) if p
    )
    lines = [details["address_line1"], details["address_line2"], city]
    footer.address = "\n".join(line for line in lines if line)[:500]
    footer.phone = details["phone"][:40]
    footer.email = details["email"]
    if footer.address or footer.phone or footer.email:
        footer.save()


def finish_if_ready() -> bool:
    """Mark setup finished when there is an association and a staff login with a role; returns whether it is."""
    if is_finished():
        return True
    association = federation.this_association()
    if association is None or not staff_ready():
        return False
    # Staff made before there was an association (an environment admin, the association entered later on the
    # screen) are linked to it now.
    for person in Person.objects.filter(account__in=_ready_staff()):
        _link_employee(person, association)
    fill_footer(association)
    row = state()
    row.completed_at, row.token_hash = timezone.now(), ""
    row.save(update_fields=["completed_at", "token_hash"])
    log.info("first-run setup finished", extra={"fields": {"organization": association.pk}})
    return True


def complete(
    *, association: Mapping[str, str], staff: Mapping[str, str] | None, password: str | None = None
) -> User | None:
    """What the setup screen saves: the association's details (those the environment sets are left out), the first
    staff account when one is asked for, then setup is finished. Raises ``ValidationError``."""
    locked = federation.environment_details()
    values = {key: value for key, value in association.items() if key not in locked}
    user = None
    with transaction.atomic():
        current = federation.this_association()
        saved = federation.save_details(current, values, by=SYNC_SUBJECT)
        if current is None:
            federation.store(saved)
        if staff is not None:
            user = first_staff(**staff, password=password)
        if not finish_if_ready():
            raise ValidationError(_("Setup is not complete: add the first staff account."))
    return user


def apply_environment() -> None:
    """The environment's part of setup: its association details, and the first staff account it names."""
    federation.apply_environment()
    admin = settings.SETUP_ADMIN
    if admin and not User.objects.filter(email__iexact=admin["email"]).exists():
        given, family = admin.get("given_name", ""), admin.get("family_name", "")
        if not (given and family):
            log.warning("OPEN_AMS_ADMIN_EMAIL is set without OPEN_AMS_ADMIN_GIVEN_NAME and _FAMILY_NAME: not made")
        else:
            first_staff(email=admin["email"], given_name=given, family_name=family)


def on_post_migrate(sender: Any, verbosity: int = 1, using: str = "default", **kwargs: Any) -> None:
    """After every ``migrate``: apply the environment, then print the setup link while setup is unfinished."""
    if using != "default":
        return
    apply_environment()
    if finish_if_ready():
        return
    token = new_token()
    if verbosity:
        # Printed, not logged: the link holds a secret, and log lines may be shipped elsewhere.
        sys.stdout.write(
            "\nFirst-run setup is not finished. Open this link to set up the association and the first staff "
            f"account (it works until setup is done, or the next migrate makes a new one):\n  {setup_url(token)}\n\n"
        )
