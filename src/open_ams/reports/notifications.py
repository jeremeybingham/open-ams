# SPDX-License-Identifier: AGPL-3.0-or-later
"""The message the reports module sends (D-0171): a background report is ready, with a link to it. The link opens only
for the person who ran it; the message holds the report's name, never its rows."""

from django.utils.translation import gettext_lazy as _

from open_ams.notifications import MessageKind, register_kind

register_kind(MessageKind("reports.ready", _("Report ready"), topic="system", merge_fields=("report", "url")))
