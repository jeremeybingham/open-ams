# SPDX-License-Identifier: AGPL-3.0-or-later
"""The message the website sends (#131): a form was submitted, to the addresses the form names. It holds the form's
title and a link to its submissions, never what was sent."""

from django.utils.translation import gettext_lazy as _

from open_ams.notifications import MessageKind, register_kind

register_kind(
    MessageKind("website.form_submitted", _("Website form submitted"), topic="system", merge_fields=("form", "url"))
)
