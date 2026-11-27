# SPDX-License-Identifier: AGPL-3.0-or-later
"""Creating message records and handing them off (D-0062). See the package docstring."""

import json
import logging
from typing import Any

from django.core.exceptions import ValidationError
from django.core.serializers.json import DjangoJSONEncoder
from django.core.validators import validate_email
from django.db import transaction
from django.template import Context
from django.template.loader import get_template
from django.utils import timezone

from open_ams.notifications.backends import backend_for, get_backend
from open_ams.notifications.kinds import MessageKind, get_kind
from open_ams.notifications.models import Batch, Message
from open_ams.people.models import EmailAddress, Person

logger = logging.getLogger(__name__)


class NoAddress(Exception):
    """The person has no email address to send to."""


def send(
    kind: str, *, to: Person | EmailAddress | str, data: dict[str, Any] | None = None, batch: Batch | None = None
) -> Message:
    """Store a message for ``to`` and queue its delivery once the current transaction commits."""
    message_kind = get_kind(kind)
    data = _checked_data(message_kind, data or {})
    person, email_address, address = _recipient(to)
    backend = backend_for(kind)
    message = Message(
        kind=kind,
        topic=message_kind.topic,
        batch=batch,
        person=person,
        email_address=email_address,
        to_address=address,
        template_key=kind,
        merge_data=data,
        backend=backend.key,
    )
    if backend.renders:
        message.subject, message.text_body, message.html_body = render(message_kind, data)
    message.save()

    from open_ams.notifications.tasks import deliver_message

    transaction.on_commit(lambda: deliver_message.defer(message_id=message.pk))
    return message


def render(kind: MessageKind, data: dict[str, Any]) -> tuple[str, str, str]:
    """The subject, text body and HTML body (empty if the kind has none) of a message, from its default templates.

    The merge data goes through JSON first, so a message renders the same from the stored record as when sent."""
    context = json.loads(json.dumps(data, cls=DjangoJSONEncoder))
    plain = Context(context, autoescape=False)
    subject = " ".join(get_template(kind.template("subject.txt")).template.render(plain).split())
    text = get_template(kind.template("body.txt")).template.render(plain).strip() + "\n"
    html = get_template(kind.template("body.html")).render(context) if kind.has_html else ""
    return subject, text, html


def deliver(message_id: int) -> None:
    """Hand one queued message to its backend, once: the record is claimed (queued to sending) and committed before
    it is sent, so a retried or duplicated job finds it claimed and does nothing. A message the worker lost while
    sending stays "sending" for staff to look at; it is never sent again by itself."""
    with transaction.atomic():
        claimed = Message.objects.filter(pk=message_id, status=Message.Status.QUEUED).update(
            status=Message.Status.SENDING
        )
    if not claimed:
        return
    message = Message.objects.get(pk=message_id)
    kind = get_kind(message.kind)
    try:
        provider_id = get_backend(message.backend).deliver(message)
    except Exception as exc:  # any failure of the backend: record its kind, never its text (D-0099)
        message.status = Message.Status.FAILED
        message.error = type(exc).__name__
        logger.warning("message %s failed: %s", message.uuid, message.error)
    else:
        message.status = Message.Status.HANDED_OFF
        message.sent_at = timezone.now()
        message.provider_message_id = provider_id
        logger.info("message %s handed off", message.uuid)
    if kind.secret:
        message.merge_data, message.text_body, message.html_body = {}, "", ""
    message.save()


def _checked_data(kind: MessageKind, data: dict[str, Any]) -> dict[str, Any]:
    unknown = set(data) - set(kind.merge_fields)
    missing = set(kind.merge_fields) - set(data)
    if unknown or missing:
        raise ValueError(
            f"Merge data for {kind.key!r} does not match its fields: "
            f"unknown {sorted(unknown)}, missing {sorted(missing)}"
        )
    return data


def _recipient(to: Person | EmailAddress | str) -> tuple[Person | None, EmailAddress | None, str]:
    if isinstance(to, Person):
        email_address = to.email_addresses.first()  # the preferred address first (the model's ordering)
        if email_address is None:
            raise NoAddress(to.pk)
        return to, email_address, email_address.email
    if isinstance(to, EmailAddress):
        return to.person, to, to.email
    try:
        validate_email(to)
    except ValidationError:
        raise ValueError("Not an email address") from None
    return None, None, to
