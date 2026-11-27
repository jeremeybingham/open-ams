# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the groups module does when two people are merged (D-0030, D-0135): terms move like any other row, but two
terms in the same position of the same group over overlapping days cannot both stay, so the merge is refused until
staff end or remove one of them."""

from typing import Any

from django.core.exceptions import ValidationError
from django.db.models import Q
from django.dispatch import receiver
from django.utils.translation import gettext as _

from open_ams.groups.models import GroupMembership
from open_ams.people.merge import person_merging


@receiver(person_merging, dispatch_uid="groups.overlapping_terms")
def refuse_overlapping_terms(sender: Any, survivor: Any, merged: Any, **kwargs: Any) -> None:
    for term in GroupMembership.objects.filter(person=merged).select_related("group", "position"):
        clash = GroupMembership.objects.filter(person=survivor, group=term.group_id, position=term.position_id)
        if term.end_date is not None:
            clash = clash.filter(Q(start_date__isnull=True) | Q(start_date__lte=term.end_date))
        if term.start_date is not None:
            clash = clash.filter(Q(end_date__isnull=True) | Q(end_date__gte=term.start_date))
        if clash.exists():
            raise ValidationError(
                _(
                    "Both people hold the position %(position)s in %(group)s on some of the same days; end or remove "
                    "one of the terms before merging."
                )
                % {"position": term.position, "group": term.group}
            )
