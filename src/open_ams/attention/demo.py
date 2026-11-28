# SPDX-License-Identifier: AGPL-3.0-or-later
"""Demo work queue states (D-0137): the oldest open item of each kind the earlier steps left is assigned to the demo
staff member, and one item is snoozed for a week."""

import datetime

from django.utils import timezone

from open_ams.attention.core import sources
from open_ams.attention.models import ItemState
from open_ams.demo import Demo, register
from open_ams.permissions import SYNC_SUBJECT


@register("attention", fills=["attention.ItemState"])
def build(demo: Demo) -> None:
    made = 0
    for s in sources():
        first = next(iter(s.items(SYNC_SUBJECT)), None)
        if first is None:
            continue
        snooze = timezone.now() + datetime.timedelta(days=7) if made == 1 else None
        ItemState.objects.create(kind=s.kind, key=first.key, assigned_to=demo.staff.user, snoozed_until=snooze)
        made += 1
    demo.count("work queue items assigned", made)
