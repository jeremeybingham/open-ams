# SPDX-License-Identifier: AGPL-3.0-or-later
"""The queue-source registry and the computed queue (D-0069, D-0163)."""

import datetime
import itertools
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Any

from django.utils import timezone
from django.utils.functional import Promise

from open_ams.permissions import Subject, can

# Each source gives at most this many items, oldest first: the queue is for work a person can get through, and a
# source with more (a large import's duplicates) says so with ``more`` instead of filling the page.
MAX_ITEMS = 500


@dataclass(frozen=True)
class Item:
    """One thing needing a person. ``key`` is stable for as long as the item exists (a record's primary key); ``title``
    and ``detail`` hold no personal data; ``url`` is the screen that resolves it, if there is one."""

    key: str
    title: str | Promise
    since: datetime.datetime
    url: str = ""
    detail: str | Promise = ""


@dataclass(frozen=True)
class QueueSource:
    kind: str
    label: str | Promise
    permission: str
    items: Callable[[Subject], Iterable[Item]]
    order: int = 100


_sources: dict[str, QueueSource] = {}


def register_source(*new: QueueSource) -> None:
    for s in new:
        if s.kind in _sources:
            raise ValueError(f"queue source {s.kind!r} is registered twice")
        _sources[s.kind] = s


def sources() -> list[QueueSource]:
    return sorted(_sources.values(), key=lambda s: (s.order, s.kind))


def source(kind: str) -> QueueSource:
    return _sources[kind]


def visible_sources(subject: Subject) -> list[QueueSource]:
    return [s for s in sources() if can(subject, s.permission)]


@dataclass
class QueueItem:
    """An item with its stored state, as the queue shows it."""

    source: QueueSource
    item: Item
    state: Any = None  # an ItemState, or None

    @property
    def kind(self) -> str:
        return self.source.kind

    @property
    def assigned_to(self) -> Any:
        return self.state.assigned_to if self.state else None

    @property
    def snoozed_until(self) -> datetime.datetime | None:
        return self.state.snoozed_until if self.state else None

    def snoozed(self, now: datetime.datetime) -> bool:
        return bool(self.snoozed_until and self.snoozed_until > now)

    @property
    def done(self) -> bool:
        return bool(self.state and self.state.done_at)


def _items(s: QueueSource, subject: Subject) -> tuple[list[Item], bool]:
    items = list(itertools.islice(s.items(subject), MAX_ITEMS + 1))
    return items[:MAX_ITEMS], len(items) > MAX_ITEMS


def queue(subject: Subject, kinds: Iterable[str] | None = None) -> tuple[list[QueueItem], set[str]]:
    """Every item of the sources the subject may see (``kinds`` narrows them), with its state, oldest first; done
    items are left out. Also the kinds that had more than ``MAX_ITEMS``."""
    from open_ams.attention.models import ItemState

    chosen = [s for s in visible_sources(subject) if kinds is None or s.kind in kinds]
    rows: list[QueueItem] = []
    more: set[str] = set()
    for s in chosen:
        items, cut = _items(s, subject)
        if cut:
            more.add(s.kind)
        states = {
            st.key: st
            for st in ItemState.objects.filter(kind=s.kind, key__in=[i.key for i in items]).select_related(
                "assigned_to"
            )
        }
        rows.extend(QueueItem(s, i, states.get(i.key)) for i in items)
    rows = [r for r in rows if not r.done]
    rows.sort(key=lambda r: r.item.since)
    return rows, more


def open_counts(subject: Subject) -> dict[str, int]:
    """Items neither done nor snoozed, by kind, for the sources the subject may see (at most ``MAX_ITEMS`` each)."""
    now = timezone.now()
    rows, _more = queue(subject)
    counts = {s.kind: 0 for s in visible_sources(subject)}
    for r in rows:
        if not r.snoozed(now):
            counts[r.kind] += 1
    return counts
