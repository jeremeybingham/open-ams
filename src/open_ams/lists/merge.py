# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the lists module does when two people are merged (D-0030, D-0170): the merged person's tags move to the
survivor except those the survivor already has, and static lists of people point to the survivor."""

from typing import Any

from django.dispatch import receiver

from open_ams.lists.models import PersonTag, SavedListRow
from open_ams.people.merge import person_merged, person_merging


@receiver(person_merging, dispatch_uid="lists.tags")
def drop_shared_tags(sender: Any, survivor: Any, merged: Any, **kwargs: Any) -> None:
    PersonTag.objects.filter(person=merged, tag__in=PersonTag.objects.filter(person=survivor).values("tag")).delete()


@receiver(person_merged, dispatch_uid="lists.static_rows")
def move_static_rows(sender: Any, survivor: Any, merged_pk: Any, **kwargs: Any) -> None:
    rows = SavedListRow.objects.filter(saved_list__source="people")
    rows.filter(row_pk=merged_pk, saved_list__in=rows.filter(row_pk=survivor.pk).values("saved_list")).delete()
    rows.filter(row_pk=merged_pk).update(row_pk=survivor.pk)
