# SPDX-License-Identifier: AGPL-3.0-or-later
"""Demo messages (D-0137): a test message batch to a few members, handed off, one failed, as the direct backend
would leave them. Nothing is sent. Reads ``members`` from the people step."""

from django.utils import timezone

from open_ams.demo import Demo, register
from open_ams.notifications.kinds import get_kind
from open_ams.notifications.models import Batch, Message
from open_ams.notifications.service import render


@register("notifications", fills=["notifications.Batch", "notifications.Message"])
def build(demo: Demo) -> None:
    kind = get_kind("notifications.test")
    data = {"site_name": "Riverbend Area Association"}
    subject, text, html = render(kind, data)
    batch = Batch.objects.create(kind=kind.key, created_by=demo.staff.user)
    people = [p for p in demo.made["members"][:20] if p.email_addresses.exists()]
    now = timezone.now()
    messages = []
    for n, person in enumerate(people):
        address = person.email_addresses.first()
        failed = n == len(people) - 1
        messages.append(
            Message(
                kind=kind.key, topic=kind.topic, batch=batch, person=person, email_address=address,
                to_address=address.email, template_key=kind.key, merge_data=data, subject=subject, text_body=text,
                html_body=html, backend="direct",
                status=Message.Status.FAILED if failed else Message.Status.HANDED_OFF,
                error="SMTPRecipientsRefused" if failed else "", sent_at=None if failed else now,
            )
        )  # fmt: skip
    Message.objects.bulk_create(messages)
    demo.count("messages", len(messages))
