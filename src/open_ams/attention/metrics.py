# SPDX-License-Identifier: AGPL-3.0-or-later
"""The work queue's gauge for ``/metrics`` (D-0099, D-0144): open items (not done, not snoozed) by kind, at most
``MAX_ITEMS`` per kind."""

from open_ams.attention.core import open_counts
from open_ams.observability import register_gauge
from open_ams.permissions import SYNC_SUBJECT


def _open():
    for kind, count in open_counts(SYNC_SUBJECT).items():
        yield (kind,), count


register_gauge("open_ams_attention_items", "Open work queue items (not done or snoozed) by kind", ["kind"], _open)
