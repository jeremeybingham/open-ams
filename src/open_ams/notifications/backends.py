# SPDX-License-Identifier: AGPL-3.0-or-later
"""Delivery backends (D-0062). v0.1 has the direct backend only; provider templates and hand-off come in v0.4 and
plug in here, chosen per kind or topic."""

from django.conf import settings
from django.core.mail import EmailMultiAlternatives

from open_ams.notifications.models import Message


class DeliveryBackend:
    key = ""
    renders = True  # whether we render the subject and bodies before handing the message off

    def deliver(self, message: Message) -> str:
        """Hand ``message`` off; return the provider's message id, if it gives one. Raise on failure."""
        raise NotImplementedError


class DirectBackend(DeliveryBackend):
    """Sends each rendered message through Django's email backend (``EMAIL_BACKEND``): SMTP, or a provider's API
    through django-anymail."""

    key = "direct"

    def deliver(self, message: Message) -> str:
        email = EmailMultiAlternatives(
            subject=message.subject,
            body=message.text_body,
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=[message.to_address],
            headers={"X-Open-AMS-Message": str(message.uuid)},
        )
        if message.html_body:
            email.attach_alternative(message.html_body, "text/html")
        email.send()
        # anymail reports the provider's id; plain SMTP has none we can read back.
        status = getattr(email, "anymail_status", None)
        return (getattr(status, "message_id", None) or "") if status else ""


_BACKENDS: dict[str, DeliveryBackend] = {DirectBackend.key: DirectBackend()}


def backend_for(kind_key: str) -> DeliveryBackend:
    """The backend for a kind of message. Every kind goes direct until the other backends exist."""
    return _BACKENDS[DirectBackend.key]


def get_backend(key: str) -> DeliveryBackend:
    return _BACKENDS[key]
