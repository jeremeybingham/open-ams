# SPDX-License-Identifier: AGPL-3.0-or-later
"""Staff roles (D-0106): a role is a Django group; ``Role`` adds what a group lacks."""

from django.contrib.auth.models import Group
from django.contrib.postgres.fields import ArrayField
from django.db import models
from django.utils.translation import gettext_lazy as _

from open_ams.history import track


@track()
class Role(models.Model):
    """The record scopes and description of one staff role (a Django group).

    ``scopes`` holds keys of registered record scopes; a role with none sees every row of the sources it has the
    permissions for. ``starter`` is the key of the starter role it was installed from, if any.
    """

    group = models.OneToOneField(
        Group, on_delete=models.CASCADE, primary_key=True, related_name="role", verbose_name=_("group")
    )
    description = models.TextField(_("description"), blank=True)
    scopes = ArrayField(models.CharField(max_length=100), default=list, blank=True, verbose_name=_("record scopes"))
    starter = models.CharField(_("starter role"), max_length=50, blank=True)

    class Meta:
        verbose_name = _("role")
        verbose_name_plural = _("roles")
        permissions = (
            ("view_sensitive", _("See sensitive personal fields")),
            ("manage_roles", _("Manage staff roles and their permissions")),
        )

    def __str__(self) -> str:
        return self.group.name


class StarterRoleInstall(models.Model):
    """What has been installed from one starter role, so ``migrate`` adds only what is new (``roles.py``).

    A starter role is created once; an association may rename, change or delete it. A permission granted to it in
    a later release is added once; one the association took away is not added back.
    """

    key = models.CharField(_("starter role"), max_length=50, unique=True)
    installed_at = models.DateTimeField(_("installed"), auto_now_add=True)
    granted = ArrayField(models.CharField(max_length=255), default=list, blank=True, verbose_name=_("granted"))

    class Meta:
        verbose_name = _("starter role install")
        verbose_name_plural = _("starter role installs")

    def __str__(self) -> str:
        return self.key
