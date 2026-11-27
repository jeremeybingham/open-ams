# SPDX-License-Identifier: AGPL-3.0-or-later
"""The registry of message kinds (D-0062, D-0066)."""

import re
from dataclasses import dataclass

from django.utils.functional import Promise

_KEY = re.compile(r"^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)+$")


@dataclass(frozen=True)
class MessageKind:
    """One kind of message a module sends.

    ``key`` is ``<module>.<name>`` and names the template folder; it is stored on every record, so it is never
    renamed. ``topic`` is the subscription topic the kind belongs to (D-0066: every kind has one; the topic list and
    opt-outs arrive in v0.4). ``merge_fields`` are the names the sender passes in ``data``: no more, no fewer.
    ``secret`` kinds carry something a person must not see later (a login code): their merge data and bodies are
    cleared once the message is handed off or fails.
    """

    key: str
    label: str | Promise
    topic: str
    merge_fields: tuple[str, ...] = ()
    secret: bool = False
    has_html: bool = False

    def __post_init__(self) -> None:
        if not _KEY.match(self.key):
            raise ValueError(f"Message kind key {self.key!r} must look like 'module.name'")
        if not self.topic:
            raise ValueError(f"Message kind {self.key!r} needs a topic (D-0066)")

    def template(self, part: str) -> str:
        return f"notifications/{self.key}/{part}"


_KINDS: dict[str, MessageKind] = {}


def register_kind(*message_kinds: MessageKind) -> None:
    for kind in message_kinds:
        if kind.key in _KINDS:
            raise ValueError(f"Message kind {kind.key!r} is registered twice")
        _KINDS[kind.key] = kind


def get_kind(key: str) -> MessageKind:
    try:
        return _KINDS[key]
    except KeyError:
        raise LookupError(f"No message kind {key!r}") from None


def kinds() -> list[MessageKind]:
    return list(_KINDS.values())
