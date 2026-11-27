# SPDX-License-Identifier: AGPL-3.0-or-later
"""Message records and batches (D-0062)."""

import uuid

from django.conf import settings
from django.core.serializers.json import DjangoJSONEncoder
from django.db import models
from django.utils.translation import gettext_lazy as _


class Batch(models.Model):
    """Messages sent together (a bill run's invoices, one staff message to a committee)."""

    uuid = models.UUIDField(_("UUID"), default=uuid.uuid4, unique=True, editable=False)
    kind = models.CharField(_("kind"))
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name=_("created by"),
    )
    created_at = models.DateTimeField(_("created"), auto_now_add=True)

    class Meta:
        verbose_name = _("message batch")
        verbose_name_plural = _("message batches")

    def __str__(self) -> str:
        return f"{self.kind} {self.uuid}"


class Message(models.Model):
    """One message to one recipient: what was sent, from which merge data, and what became of it.

    ``to_address`` is the address it went to, kept even when the person later changes or removes theirs. The bodies
    are pruned after ``RETENTION_MESSAGE_BODIES_DAYS`` (D-0108); the record and its status stay.
    """

    class Status(models.TextChoices):
        QUEUED = "queued", _("Queued")
        SENDING = "sending", _("Sending")
        HANDED_OFF = "handed_off", _("Handed off")
        DELIVERED = "delivered", _("Delivered")
        BOUNCED = "bounced", _("Bounced")
        COMPLAINED = "complained", _("Complained")
        FAILED = "failed", _("Failed")

    uuid = models.UUIDField(_("UUID"), default=uuid.uuid4, unique=True, editable=False)
    kind = models.CharField(_("kind"))
    topic = models.CharField(_("topic"))
    batch = models.ForeignKey(
        Batch, on_delete=models.PROTECT, null=True, blank=True, related_name="messages", verbose_name=_("batch")
    )
    person = models.ForeignKey(
        "people.Person",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="messages",
        verbose_name=_("person"),
    )
    email_address = models.ForeignKey(
        "people.EmailAddress",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="messages",
        verbose_name=_("email address"),
    )
    to_address = models.EmailField(_("sent to"))
    template_key = models.CharField(_("template"))
    template_version = models.PositiveIntegerField(_("template version"), default=1)
    merge_data = models.JSONField(_("merge data"), default=dict, blank=True, encoder=DjangoJSONEncoder)
    subject = models.CharField(_("subject"), blank=True)
    text_body = models.TextField(_("text body"), blank=True)
    html_body = models.TextField(_("HTML body"), blank=True)
    backend = models.CharField(_("delivery backend"))
    status = models.CharField(_("status"), choices=Status.choices, default=Status.QUEUED)
    provider_message_id = models.CharField(_("provider message ID"), blank=True)
    error = models.CharField(_("error"), blank=True, help_text=_("The kind of error only; never the message text."))
    created_at = models.DateTimeField(_("created"), auto_now_add=True)
    sent_at = models.DateTimeField(_("handed off"), null=True, blank=True)
    body_pruned_at = models.DateTimeField(_("body pruned"), null=True, blank=True)

    class Meta:
        verbose_name = _("message")
        verbose_name_plural = _("messages")
        ordering = ("-created_at", "-pk")
        indexes = (
            models.Index(fields=["person", "-created_at"], name="notifications_message_person"),
            models.Index(fields=["status"], name="notifications_message_status"),
        )
        permissions = (("view_message_body", _("Can see the bodies of messages")),)

    def __str__(self) -> str:
        return f"{self.kind} {self.uuid}"
