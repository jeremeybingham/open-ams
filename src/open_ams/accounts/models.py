# SPDX-License-Identifier: AGPL-3.0-or-later
"""The user model (D-0031): a login, by email address. Not every person has one; a person has at most one
(``Person.account``). Staff are persons too."""

from typing import Any, ClassVar

from django.conf import settings
from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models
from django.db.models.functions import Lower
from django.utils.translation import gettext_lazy as _

from open_ams.history import track


class UserManager(BaseUserManager):
    use_in_migrations = True

    def _create(self, email: str, password: str | None, **extra: Any) -> User:
        if not email:
            raise ValueError("A user needs an email address")
        user = self.model(email=self.normalize_email(email), **extra)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()  # logs in by emailed code or sets a password through a reset (D-0078)
        user.save(using=self._db)
        return user

    def create_user(self, email: str, password: str | None = None, **extra: Any) -> User:
        extra.setdefault("is_staff", False)
        extra.setdefault("is_superuser", False)
        return self._create(email, password, **extra)

    def create_superuser(self, email: str, password: str | None = None, **extra: Any) -> User:
        extra.setdefault("is_staff", True)
        extra.setdefault("is_superuser", True)
        return self._create(email, password, **extra)

    def get_by_natural_key(self, email: str) -> User:
        return self.get(email__iexact=email)


# The password hash and last_login stay out of the history: one is a secret, the other changes at every login
# (LoginRecord covers that).
@track(exclude=["password", "last_login"])
class User(AbstractUser):
    username = None
    email = models.EmailField(_("email address"), unique=True)

    USERNAME_FIELD = "email"
    EMAIL_FIELD = "email"
    REQUIRED_FIELDS: ClassVar[list[str]] = []

    objects = UserManager()

    class Meta(AbstractUser.Meta):
        swappable = "AUTH_USER_MODEL"
        constraints = (models.UniqueConstraint(Lower("email"), name="accounts_user_email_unique_ci"),)

    def __str__(self) -> str:
        return self.email

    @property
    def display_name(self) -> str:
        """How staff screens name the user: the full name, or the email address when there is none (#213)."""
        return self.get_full_name() or self.email


# The links to roles and permissions, tracked through proxy models so their trigger migrations are ours.
@track()
class TrackedUserGroup(User.groups.through):
    class Meta:
        proxy = True


@track()
class TrackedUserPermission(User.user_permissions.through):
    class Meta:
        proxy = True


class Invitation(models.Model):
    """An invitation to a person to start using the portal (#183, D-0201): its link sets up the login. Only a hash of
    the link's token is stored, so the table never holds something that opens a login. At most one unused invitation
    per person: a resend replaces the old one. ``next_path`` is where the person lands once the login is set up."""

    person = models.ForeignKey(
        "people.Person", on_delete=models.CASCADE, related_name="invitations", verbose_name=_("person")
    )
    token_hash = models.CharField(max_length=64, unique=True, editable=False)
    next_path = models.CharField(_("go to"), max_length=200, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(_("sent"), auto_now_add=True)
    expires_at = models.DateTimeField(_("expires"))
    used_at = models.DateTimeField(_("used"), null=True, blank=True)

    class Meta:
        verbose_name = _("invitation")
        verbose_name_plural = _("invitations")
        permissions = (("manage_login", _("Can disable and enable a person's login")),)

    def __str__(self) -> str:
        return f"{self.person_id} {self.created_at:%Y-%m-%d}"
