# SPDX-License-Identifier: AGPL-3.0-or-later
"""Message gauges for ``/metrics`` (D-0099, D-0144): messages waiting or being sent, and the ones that failed,
bounced or drew a complaint (outbound delivery failures; alert on their increase).

Delivered and handed-off messages are left out: message records are kept for years, so that count would only grow.
"""

from django.db.models import Count

from open_ams.notifications.models import Message
from open_ams.observability import register_gauge

STATUSES = (
    Message.Status.QUEUED,
    Message.Status.SENDING,
    Message.Status.FAILED,
    Message.Status.BOUNCED,
    Message.Status.COMPLAINED,
)


def _messages():
    counts = dict(
        Message.objects.filter(status__in=STATUSES).values_list("status").annotate(count=Count("pk")).order_by()
    )
    for status in STATUSES:
        yield (str(status),), counts.get(status, 0)


register_gauge(
    "open_ams_messages",
    "Messages waiting, being sent, failed, bounced or complained about, by status",
    ["status"],
    _messages,
)
