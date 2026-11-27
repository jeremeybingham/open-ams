# SPDX-License-Identifier: AGPL-3.0-or-later
"""The notification module's own message kind: a test message, to check an install's email setup."""

from django.utils.translation import gettext_lazy as _

from open_ams.notifications.kinds import MessageKind, register_kind

register_kind(
    MessageKind("notifications.test", _("Test message"), topic="system", merge_fields=("site_name",), has_html=True)
)
