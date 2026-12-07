# SPDX-License-Identifier: AGPL-3.0-or-later
"""Portal logins for people who have none (#183, D-0201, D-0031).

- ``invite`` sends a person an invitation by message (``accounts.invitation``) to their preferred email address. Its
  link holds a random token of which only a hash is stored. A resend replaces the unused invitation before it; an
  invitation expires after ``INVITATION_DAYS`` and works once.
- ``accept`` makes the login for the person (by that address, which the link confirms), with the password the person
  chose or none (they then sign in by emailed code), and returns the new user.
- ``create_login`` is the same without an invitation, for a person who proved the address another way (the signup
  by code in ``open_ams.memberships.signup``).
- ``disable`` and ``enable`` turn a person's login off and on; a staff login is never changed from here.

Staff and API clients need ``accounts.add_invitation`` to invite and ``accounts.manage_login`` to disable or enable,
and the person must be in their record scope. Log lines carry ids only (D-0099).
"""

import datetime
import hashlib
import logging
import secrets

from allauth.account.models import EmailAddress as LoginAddress
from django.conf import settings
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from open_ams import notifications
from open_ams.accounts.models import Invitation, User
from open_ams.people.models import Person
from open_ams.permissions import Subject, can, scoped

log = logging.getLogger(__name__)

INVITATION_DAYS = 14
ADD, MANAGE = "accounts.add_invitation", "accounts.manage_login"


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _allowed(by: Subject, person: Person, permission: str) -> None:
    if not can(by, permission) or not scoped(by, "people", Person.objects.filter(pk=person.pk)).exists():
        raise PermissionDenied(permission)


def login_of(person: Person) -> User | None:
    return person.account


def pending(person: Person) -> Invitation | None:
    """The invitation sent and neither used nor expired, if any."""
    return (
        person.invitations.filter(used_at__isnull=True, expires_at__gt=timezone.now()).order_by("-created_at").first()
    )


def address_of(person: Person) -> str:
    """The email address an invitation goes to: the preferred one."""
    email = person.email_addresses.first()
    if email is None:
        raise ValidationError(_("This person has no email address to send an invitation to."))
    return email.email


def check_can_invite(person: Person) -> str:
    """The address an invitation would go to; raises ``ValidationError`` when the person cannot be invited."""
    if person.account_id is not None:
        raise ValidationError(_("This person already has a login."))
    address = address_of(person)
    if User.objects.filter(email__iexact=address).exists():
        raise ValidationError(_("The email address is already the login of someone else."))
    return address


def invite(person: Person, *, by: Subject, base_url: str, next_path: str = "", membership_type: str = "") -> Invitation:
    """Send (or send again) the invitation. ``base_url`` is the address the link starts with. ``membership_type``
    (a label) is named in the message when the invitation comes with a started application."""
    _allowed(by, person, ADD)
    check_can_invite(person)
    return send_invitation(
        person, by_user=by.user, base_url=base_url, next_path=next_path, membership_type=membership_type
    )


def send_invitation(
    person: Person, *, by_user: User | None, base_url: str, next_path: str = "", membership_type: str = ""
) -> Invitation:
    """The invitation itself, once the caller has checked the permissions (``invite`` and the application start)."""
    token = secrets.token_urlsafe(32)
    with transaction.atomic():
        person.invitations.filter(used_at__isnull=True).delete()
        invitation = Invitation.objects.create(
            person=person,
            token_hash=_hash(token),
            next_path=next_path,
            created_by=by_user if by_user is not None and by_user.pk else None,
            expires_at=timezone.now() + datetime.timedelta(days=INVITATION_DAYS),
        )
        from open_ams.accounts.urls import invitation_path

        notifications.send(
            "accounts.invitation",
            to=person,
            data={
                "invite_url": base_url.rstrip("/") + invitation_path(token),
                "days": INVITATION_DAYS,
                "membership_type": membership_type,
            },
        )
    log.info("portal invitation sent", extra={"fields": {"person": person.pk}})
    return invitation


def find(token: str) -> Invitation | None:
    """The usable invitation for a link's token, or ``None`` (unknown, used, expired, or the person has a login)."""
    invitation = Invitation.objects.select_related("person").filter(token_hash=_hash(token)).first()
    if invitation is None or invitation.used_at is not None or invitation.expires_at <= timezone.now():
        return None
    if invitation.person.account_id is not None:
        return None
    return invitation


def create_login(person: Person, address: str, *, password: str | None = None) -> User:
    """Make the login for ``person`` by ``address``, whose owner has proved they read it. Raises ``ValidationError``
    when the person has a login or the address is a login already."""
    with transaction.atomic():
        locked = Person.objects.select_for_update().get(pk=person.pk)
        if locked.account_id is not None:
            raise ValidationError(_("This person already has a login."))
        try:
            with transaction.atomic():
                user = User.objects.create_user(address, password=password or None)
        except IntegrityError:
            raise ValidationError(_("The email address is already the login of someone else.")) from None
        LoginAddress.objects.filter(user=user, email__iexact=address).update(verified=True, primary=True)
        locked.account = user
        locked.save(update_fields=["account"])
        person.account = user
    log.info("portal login made", extra={"fields": {"person": person.pk}})
    return user


def accept(invitation: Invitation, *, password: str | None = None) -> User:
    """Use the invitation: make the login and mark it used."""
    with transaction.atomic():
        invitation = Invitation.objects.select_for_update().get(pk=invitation.pk)
        if invitation.used_at is not None:
            raise ValidationError(_("This invitation was already used."))
        user = create_login(invitation.person, address_of(invitation.person), password=password)
        invitation.used_at = timezone.now()
        invitation.save(update_fields=["used_at"])
    return user


def _manageable(by: Subject, person: Person) -> User:
    _allowed(by, person, MANAGE)
    user = person.account
    if user is None:
        raise ValidationError(_("This person has no login."))
    if user.is_staff or user.is_superuser:
        raise PermissionDenied(MANAGE)  # a staff login is managed with the staff roles, never from a person's page
    return user


def disable(person: Person, *, by: Subject) -> User:
    user = _manageable(by, person)
    user.is_active = False
    user.save(update_fields=["is_active"])
    log.info("portal login disabled", extra={"fields": {"person": person.pk}})
    return user


def enable(person: Person, *, by: Subject) -> User:
    user = _manageable(by, person)
    user.is_active = True
    user.save(update_fields=["is_active"])
    log.info("portal login enabled", extra={"fields": {"person": person.pk}})
    return user


def base_url_for(request=None) -> str:
    """Where invitation links start: ``OPEN_AMS_BASE_URL``, else the request's own address."""
    if settings.WAGTAILADMIN_BASE_URL:
        return settings.WAGTAILADMIN_BASE_URL
    if request is not None:
        return request.build_absolute_uri("/")
    raise ValidationError(_("Set OPEN_AMS_BASE_URL so that links in messages know the address."))
