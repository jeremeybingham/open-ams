# SPDX-License-Identifier: AGPL-3.0-or-later
"""The directory's extension point (D-0025, D-0193): searches a layer adds, such as Find a REALTOR® (D-0092)::

    register_directory_search(
        DirectorySearch("designation", _("Designation"), apply=with_designation, choices=designations)
    )

``apply`` gets the listed people and the value asked for and returns the people it keeps; read anything it joins
through the permission service as the directory reader. ``choices`` (when given) returns ``(value, label)`` pairs
and makes the search a list to pick from; without it the search is a text box. ``public`` searches are offered on
the website and in the snippet too; the others only to members and API clients.
"""

from collections.abc import Callable
from dataclasses import dataclass

from django.db.models import QuerySet
from django.utils.functional import Promise


@dataclass(frozen=True)
class DirectorySearch:
    key: str
    label: str | Promise
    apply: Callable[[QuerySet, str], QuerySet]
    choices: Callable[[], list[tuple[str, str]]] | None = None
    public: bool = False


_SEARCHES: dict[str, DirectorySearch] = {}
RESERVED = frozenset({"q", "type", "page", "limit", "offset"})


def register_directory_search(search: DirectorySearch, *, replace: bool = False) -> None:
    if search.key in RESERVED:
        raise ValueError(f"directory search {search.key!r} uses a reserved name")
    if search.key in _SEARCHES and not replace:
        raise ValueError(f"directory search {search.key!r} is registered twice; pass replace=True")
    _SEARCHES[search.key] = search


def searches(*, public: bool = False) -> list[DirectorySearch]:
    found = sorted(_SEARCHES.values(), key=lambda s: s.key)
    return [s for s in found if s.public] if public else found
