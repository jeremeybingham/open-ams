# SPDX-License-Identifier: AGPL-3.0-or-later
"""The directory's part of the permission service (D-0106, D-0193): the directory reader's scopes and the grants.

The directory reader sees the people listed (a current membership with this association, of a type with the
"directory" benefit, no opt-out, the directory on), their preferred email address, phone and address, their current
relationships and their listed memberships. Its fields are those the people and memberships modules offer it.
Opt-outs are staff records: executive and membership staff add and remove them, other roles view them.
"""

from django.db.models import Q
from django.utils.translation import gettext_lazy as _

from open_ams.permissions import Actor, Scope, Subject, grant, register_scope

BENEFIT = "directory"
_READER = frozenset({Actor.DIRECTORY})


def listed_memberships() -> Q:
    """Memberships that list their holder: current, with this association, of a type with the benefit."""
    from open_ams.memberships.models import HOLDING
    from open_ams.people.federation import this_association

    association = this_association()
    if association is None:
        return Q(pk__in=[])
    return Q(
        status__in=HOLDING,
        association=association,
        type__benefits__contains=[BENEFIT],
        person__isnull=False,
        person__directory_opt_out__isnull=True,
    )


def _on() -> bool:
    from open_ams.directory.models import DirectorySettings

    return DirectorySettings.load().enabled


def _listed_ids():
    from open_ams.memberships.models import Membership

    return Membership.objects.filter(listed_memberships()).values("person")


def _people(subject: Subject) -> Q:
    return Q(pk__in=_listed_ids()) if _on() else Q(pk__in=[])


def _of_listed(subject: Subject) -> Q:
    return Q(person__in=_listed_ids()) if _on() else Q(pk__in=[])


def _preferred(subject: Subject) -> Q:
    return _of_listed(subject) & Q(is_preferred=True)


def _current_relationships(subject: Subject) -> Q:
    from open_ams.memberships.models import association_today

    return _of_listed(subject) & (Q(end_date__isnull=True) | Q(end_date__gte=association_today()))


def _memberships(subject: Subject) -> Q:
    return listed_memberships() if _on() else Q(pk__in=[])


register_scope(
    Scope("directory_people", "people", _("Listed in the member directory"), _people, actors=_READER),
    Scope("directory_email_addresses", "email_addresses", _("Listed people's preferred email"), _preferred,
          actors=_READER),
    Scope("directory_phones", "phones", _("Listed people's preferred phone"), _preferred, actors=_READER),
    Scope("directory_addresses", "addresses", _("Listed people's preferred address"), _preferred, actors=_READER),
    Scope("directory_relationships", "relationships", _("Listed people's current relationships"),
          _current_relationships, actors=_READER),
    Scope("directory_memberships", "memberships", _("Memberships that list their holder"), _memberships,
          actors=_READER),
)  # fmt: skip

_OPT_OUT = [f"directory.{action}_optout" for action in ("view", "add", "delete")]
grant("executive", *_OPT_OUT, "directory.change_directorysettings")
grant("membership", *_OPT_OUT)
for role in ("accounting", "education", "read_only"):
    grant(role, "directory.view_optout")
