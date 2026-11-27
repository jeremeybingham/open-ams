# SPDX-License-Identifier: AGPL-3.0-or-later
"""The notifications' part of the permission service (D-0106, 9.16): staff who see people see the message records;
the bodies need ``notifications.view_message_body`` (the communications permission)."""

from open_ams.permissions import grant

_BODY = "notifications.view_message_body"

grant("executive", "notifications.view_message", "notifications.view_batch", _BODY)
grant("membership", "notifications.view_message", "notifications.view_batch", _BODY)
for role in ("accounting", "education", "read_only"):
    grant(role, "notifications.view_message", "notifications.view_batch")
