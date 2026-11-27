# SPDX-License-Identifier: AGPL-3.0-or-later
"""Sending messages (D-0062): every message is stored as a message record first, then handed to a delivery backend
by a background job. No module sends email directly.

A module registers the kinds of message it sends in its ``notifications.py`` (found at start-up), with the merge
fields each offers, and ships the default templates in ``templates/notifications/<kind>/``: ``subject.txt``,
``body.txt`` and, if it has one, ``body.html``::

    from django.utils.translation import gettext_lazy as _
    from open_ams.notifications import MessageKind, register_kind

    register_kind(MessageKind("events.confirmation", _("Registration confirmed"), topic="events",
                              merge_fields=("event_name", "starts_at")))

and sends with ``send("events.confirmation", to=person, data={"event_name": ..., "starts_at": ...})``. ``to`` is a
Person (their preferred email address), an EmailAddress, or a plain address for someone with no person record (a
login code to a new account). The merge data is stored as JSON with the record; the direct backend renders the
message when it is created, and the delivery job hands it off once (each record is claimed before it is sent, so a
retried job never sends it twice). A kind marked ``secret`` (login codes, password resets) has its merge data and
bodies cleared as soon as it is handed off or fails.

This is the minimal module of v0.1: one backend (direct: Django's email backend, so SMTP or a provider through
django-anymail, chosen by ``EMAIL_BACKEND``), default templates only. Subscription topics and opt-outs (D-0066),
staff-edited templates (D-0064), delivery events (D-0063) and the provider-template and hand-off backends come in v0.4.
"""

from typing import Any

from open_ams.notifications.kinds import MessageKind, get_kind, kinds, register_kind


def __getattr__(name: str) -> Any:
    # The service needs the models, which are not ready while apps load; kinds are registered before that.
    if name in {"send", "NoAddress"}:
        from open_ams.notifications import service

        return getattr(service, name)
    raise AttributeError(name)


__all__ = ["MessageKind", "NoAddress", "get_kind", "kinds", "register_kind", "send"]
