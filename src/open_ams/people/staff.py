# SPDX-License-Identifier: AGPL-3.0-or-later
"""The member page's extension point (D-0025, D-0120): modules above people and layers add panels and tabs.

A panel is a template and a function that builds its context for one person. It goes on the Overview tab, or on a
tab of its own (``tab=``, labelled ``tab_label``). The context function gets the request and the person and returns
``None`` to leave the panel out, for example when the staff user may not see what it shows; it checks fields and
records through the permission service like every other view::

    from open_ams.people.staff import MemberPanel, register_member_panel

    register_member_panel(MemberPanel("groups", _("Groups"), "groups/staff/member_panel.html", groups_context))

Register from the app's ``AppConfig.ready``. ``register_organization_panel`` does the same for the organization page
(Overview only); its template gets the organization as ``person``.
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from django.http import HttpRequest
from django.utils.functional import Promise

OVERVIEW = "overview"


@dataclass(frozen=True)
class MemberPanel:
    key: str
    label: str | Promise
    template: str
    context: Callable[[HttpRequest, Any], dict[str, Any] | None]
    tab: str = OVERVIEW
    tab_label: str | Promise = ""
    order: int = 100


_PANELS: dict[str, MemberPanel] = {}


def register_member_panel(panel: MemberPanel) -> None:
    if panel.key in _PANELS:
        raise ValueError(f"member page panel {panel.key!r} is registered twice")
    if panel.tab != OVERVIEW and not panel.tab_label:
        raise ValueError(f"member page panel {panel.key!r} is on its own tab and needs a tab_label")
    _PANELS[panel.key] = panel


def member_panels() -> list[MemberPanel]:
    return sorted(_PANELS.values(), key=lambda p: (p.order, p.key))


# The organization page has the same extension point, Overview only (#182): a panel's context function gets the
# request and the organization.
_ORGANIZATION_PANELS: dict[str, MemberPanel] = {}


def register_organization_panel(panel: MemberPanel) -> None:
    if panel.key in _ORGANIZATION_PANELS:
        raise ValueError(f"organization page panel {panel.key!r} is registered twice")
    if panel.tab != OVERVIEW:
        raise ValueError(f"organization page panel {panel.key!r}: the organization page has panels on Overview only")
    _ORGANIZATION_PANELS[panel.key] = panel


def organization_panels() -> list[MemberPanel]:
    return sorted(_ORGANIZATION_PANELS.values(), key=lambda p: (p.order, p.key))
