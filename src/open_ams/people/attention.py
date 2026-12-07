# SPDX-License-Identifier: AGPL-3.0-or-later
"""The people module's work queue source (D-0069, D-0030): possible duplicates staff have not merged or dismissed.
The item links to the compare-and-merge screen (#185); the title holds no names."""

from django.urls import reverse
from django.utils.translation import gettext_lazy as _

from open_ams.attention import Item, QueueSource, register_source
from open_ams.people.models import DuplicatePair
from open_ams.permissions import Subject, scoped


def _reasons(pair: DuplicatePair) -> str:
    found = [
        label
        for flag, label in (
            (pair.similar_name, _("similar name")),
            (pair.same_email, _("same email address")),
            (pair.same_phone, _("same phone")),
        )
        if flag
    ]
    return ", ".join(str(f) for f in found)


def _pairs(subject: Subject):
    pairs = scoped(subject, "duplicate_pairs", DuplicatePair.objects.filter(status=DuplicatePair.Status.OPEN))
    for pair in pairs.order_by("found_at", "pk"):
        yield Item(
            key=str(pair.pk),
            title=_("Possible duplicate: member records %(a)s and %(b)s")
            % {"a": pair.person_a_id, "b": pair.person_b_id},
            since=pair.found_at,
            url=reverse("open_ams_people:merge", args=[pair.person_a_id, pair.person_b_id]),
            detail=_reasons(pair),
        )


register_source(QueueSource("duplicate_pairs", _("Possible duplicates"), "people.merge_person", _pairs, order=200))
