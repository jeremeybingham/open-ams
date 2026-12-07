# SPDX-License-Identifier: AGPL-3.0-or-later
"""Where the first-run setup stands (D-0206): one row."""

from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _


class SetupState(models.Model):
    """Whether the first-run setup is finished, and the hash of the setup link's current token (never the token)."""

    token_hash = models.CharField(_("token hash"), max_length=64, blank=True)
    token_created_at = models.DateTimeField(_("token made"), null=True, blank=True)
    completed_at = models.DateTimeField(_("finished"), null=True, blank=True)

    class Meta:
        verbose_name = _("first-run setup")
        constraints = (models.CheckConstraint(condition=Q(pk=1), name="setup_setupstate_one_row"),)

    def __str__(self) -> str:
        return "finished" if self.completed_at else "pending"
