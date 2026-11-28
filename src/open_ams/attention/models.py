# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the work queue stores (D-0069, D-0163): only an item's assignment, snooze and done, by kind and key. The
items themselves are computed by their sources."""

from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _

from open_ams.history import track


@track()
class ItemState(models.Model):
    kind = models.CharField(_("kind"), max_length=50)
    key = models.CharField(_("key"), max_length=100)
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name=_("assigned to"),
    )
    snoozed_until = models.DateTimeField(_("snoozed until"), null=True, blank=True)
    done_at = models.DateTimeField(_("done"), null=True, blank=True)
    done_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name=_("done by"),
    )
    updated_at = models.DateTimeField(_("updated"), auto_now=True)

    class Meta:
        verbose_name = _("work queue item state")
        verbose_name_plural = _("work queue item states")
        constraints = (models.UniqueConstraint(fields=["kind", "key"], name="attention_itemstate_unique_item"),)
        permissions = (("view_job_problems", _("Can see failed and stuck background jobs")),)

    def __str__(self) -> str:
        return f"{self.kind}:{self.key}"
