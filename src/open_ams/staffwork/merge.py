# SPDX-License-Identifier: AGPL-3.0-or-later
"""What staffwork does when two people are merged (D-0030): notes move with every other row that points to the merged
person; tasks link to a record through a content type, so they are repointed here before the merge starts."""

from typing import Any

from django.contrib.contenttypes.models import ContentType
from django.dispatch import receiver

from open_ams.people.merge import person_merging
from open_ams.staffwork.models import Task


@receiver(person_merging, dispatch_uid="staffwork.repoint_tasks")
def repoint_tasks(sender: Any, survivor: Any, merged: Any, **kwargs: Any) -> None:
    Task.objects.filter(link_type=ContentType.objects.get_for_model(merged), link_id=merged.pk).update(
        link_id=survivor.pk
    )
