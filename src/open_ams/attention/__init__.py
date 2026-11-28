# SPDX-License-Identifier: AGPL-3.0-or-later
"""The "Needs attention" work queue (D-0069, D-0163): one staff view of everything waiting for a person.

Items are computed, not copied. Each module registers **queue sources** in its ``attention.py`` (found at start-up)::

    from django.utils.translation import gettext_lazy as _
    from open_ams.attention import Item, QueueSource, register_source

    def _pairs(subject):
        for pair in scoped(subject, "duplicate_pairs").filter(status="open"):
            yield Item(key=str(pair.pk), title=_("Possible duplicate"), since=pair.found_at, url=...)

    register_source(QueueSource("duplicate_pairs", _("Possible duplicates"), "people.merge_person", _pairs))

A source is shown to staff holding its permission; its function gets the staff subject and reads through the
permission service (``scoped``), oldest first. Titles and details carry no names or addresses: the linked screen
shows the record through the field policy. The ``ItemState`` table keeps only assignment, snooze and done, by kind and
key; items without a natural end are cleared with "done".
"""

from open_ams.attention.core import (
    MAX_ITEMS,
    Item,
    QueueItem,
    QueueSource,
    open_counts,
    queue,
    register_source,
    source,
    sources,
    visible_sources,
)

__all__ = [
    "MAX_ITEMS",
    "Item",
    "QueueItem",
    "QueueSource",
    "open_counts",
    "queue",
    "register_source",
    "source",
    "sources",
    "visible_sources",
]
