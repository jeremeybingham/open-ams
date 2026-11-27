# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the notifications offer for reporting (D-0070): message records; the bodies need the communications
permission (9.16), and merge data is not offered."""

from django.utils.translation import gettext_lazy as _

from open_ams.reporting import Field, Relation, Source, register

_BODY = "notifications.view_message_body"

register(
    Source(
        key="messages",
        model="notifications.Message",
        label=_("Messages"),
        permission="notifications.view_message",
        fields=(
            Field("uuid", personal=False),
            Field("kind", groupable=True, personal=False),
            Field("topic", groupable=True, personal=False),
            Field("to_address"),
            Field("subject"),
            Field("text_body", permission=_BODY, filterable=False),
            Field("status", groupable=True, personal=False),
            Field("error", groupable=True, personal=False),
            Field("created_at", personal=False),
            Field("sent_at", personal=False),
        ),
        relations=(Relation("person", target="people", label=_("person")),),
    )
)
