# SPDX-License-Identifier: AGPL-3.0-or-later
"""The user model (D-0031): a login, by email address. Not every person has one; a person has at most one
(``Person.account``). Staff are persons too."""

from typing import Any, ClassVar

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


# The links to roles and permissions, tracked through proxy models so their trigger migrations are ours.
@track()
class TrackedUserGroup(User.groups.through):
    class Meta:
        proxy = True


@track()
class TrackedUserPermission(User.user_permissions.through):
    class Meta:
        proxy = True
