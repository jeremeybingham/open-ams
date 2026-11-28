# SPDX-License-Identifier: AGPL-3.0-or-later
"""The notifications' work queue source (D-0069, D-0062): messages that failed, bounced or drew a complaint. The item
links to the person's member page when the message had one; the title holds the kind of message, never the address."""

from django.urls import reverse
from django.utils.translation import gettext_lazy as _

from open_ams.attention import Item, QueueSource, register_source
from open_ams.notifications.models import Message
from open_ams.permissions import Subject, scoped

FAILED = (Message.Status.FAILED, Message.Status.BOUNCED, Message.Status.COMPLAINED)


def _messages(subject: Subject):
    messages = scoped(subject, "messages", Message.objects.filter(status__in=FAILED))
    for message in messages.order_by("created_at", "pk"):
        yield Item(
            key=str(message.pk),
            title=_("%(status)s: %(kind)s") % {"status": message.get_status_display(), "kind": message.kind},
            since=message.sent_at or message.created_at,
            url=reverse("open_ams_people:member", args=[message.person_id]) if message.person_id else "",
            detail=message.error,
        )


register_source(
    QueueSource("failed_messages", _("Failed message deliveries"), "notifications.view_message", _messages, order=400)
)
