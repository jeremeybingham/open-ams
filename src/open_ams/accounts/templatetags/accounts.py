# SPDX-License-Identifier: AGPL-3.0-or-later
from django import template

from open_ams.accounts.notifications import NOTICE_EVENTS

register = template.Library()


@register.simple_tag
def notice_text(event: str) -> str:
    """The sentence for one security notice event (the message is rendered from its stored merge data)."""
    return str(NOTICE_EVENTS[event])
