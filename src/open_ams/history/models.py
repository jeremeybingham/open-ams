# SPDX-License-Identifier: AGPL-3.0-or-later
"""History of staff accounts, and the login and access records (D-0100)."""

import pgtrigger
from django.conf import settings
from django.contrib.auth.models import Group, User
from django.contrib.contenttypes.models import ContentType
from django.db import models
from django.utils.translation import gettext_lazy as _

from open_ams.history.core import track


# Accounts and what they may do, tracked through proxy models so the triggers' migrations are ours, not Django's.
# The password hash and last_login stay out of the history: one is a secret, the other changes at every login
# (LoginRecord covers that).
@track(exclude=["password", "last_login"])
class TrackedUser(User):
    class Meta:
        proxy = True


@track()
class TrackedUserGroup(User.groups.through):
    class Meta:
        proxy = True


@track()
class TrackedUserPermission(User.user_permissions.through):
    class Meta:
        proxy = True


# Roles are groups (D-0106): their names and permissions are tracked too.
@track()
class TrackedGroup(Group):
    class Meta:
        proxy = True


@track()
class TrackedGroupPermission(Group.permissions.through):
    class Meta:
        proxy = True


# Records are never edited, only pruned (D-0108).
_NO_UPDATES = pgtrigger.Protect(name="no_updates", operation=pgtrigger.Update)


class LoginRecord(models.Model):
    class Event(models.TextChoices):
        LOGIN = "login", _("Logged in")
        LOGOUT = "logout", _("Logged out")
        FAILED = "failed", _("Failed login")

    at = models.DateTimeField(_("when"), auto_now_add=True, db_index=True)
    event = models.CharField(_("event"), max_length=10, choices=Event.choices)
    # Set on a failed login only when the name given belongs to an account; the name typed is never stored.
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name=_("user"),
    )
    ip_address = models.GenericIPAddressField(_("IP address"), null=True, blank=True)
    user_agent = models.CharField(_("browser"), max_length=300, blank=True)

    class Meta:
        verbose_name = _("login record")
        verbose_name_plural = _("login records")
        triggers = (_NO_UPDATES,)

    def __str__(self) -> str:
        return f"{self.get_event_display()} {self.at:%Y-%m-%d %H:%M}"


class AccessRecord(models.Model):
    at = models.DateTimeField(_("when"), auto_now_add=True, db_index=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name=_("user"),
    )
    action = models.CharField(_("action"), max_length=50)
    content_type = models.ForeignKey(
        ContentType, on_delete=models.PROTECT, null=True, blank=True, related_name="+", verbose_name=_("record type")
    )
    object_id = models.CharField(_("record id"), max_length=64, blank=True)
    target = models.CharField(_("target"), max_length=200, blank=True)

    class Meta:
        verbose_name = _("access record")
        verbose_name_plural = _("access records")
        indexes = (models.Index(fields=["content_type", "object_id"]),)
        triggers = (_NO_UPDATES,)

    def __str__(self) -> str:
        return f"{self.action} {self.at:%Y-%m-%d %H:%M}"
