# SPDX-License-Identifier: AGPL-3.0-or-later
"""The portal's pages, for its navigation and home page (D-0025, D-0075).

A module or layer adds a page from its ``AppConfig.ready``::

    register_page(PortalPage("invoices", _("Invoices"), "billing_portal:invoices", order=30))

``show`` decides per request whether the page is listed (a broker page only for brokers); it should be cheap.

A module adds a section to the profile page the same way: ``register_profile_section(ProfileSection(...))``.
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from django.http import HttpRequest
from django.utils.functional import Promise


@dataclass(frozen=True)
class PortalPage:
    key: str
    label: str | Promise
    url_name: str
    order: int = 100
    description: str | Promise = ""
    show: Callable[[HttpRequest], bool] | None = None


_PAGES: dict[str, PortalPage] = {}


def register_page(page: PortalPage, *, replace: bool = False) -> None:
    if page.key in _PAGES and not replace:
        raise ValueError(f"portal page {page.key!r} is registered twice; pass replace=True")
    _PAGES[page.key] = page


def pages(request: HttpRequest | None = None) -> list[PortalPage]:
    """The registered pages in order; with a request, only those ``show`` allows."""
    listed: list[Any] = sorted(_PAGES.values(), key=lambda p: (p.order, p.key))
    if request is None:
        return listed
    return [page for page in listed if page.show is None or page.show(request)]


@dataclass(frozen=True)
class ProfileSection:
    """A section a module or layer adds to the profile page (D-0193): a template and a function that builds its
    context for the signed-in person, or returns ``None`` to leave the section out."""

    key: str
    template: str
    context: Callable[[HttpRequest, Any], dict[str, Any] | None]
    order: int = 100


_SECTIONS: dict[str, ProfileSection] = {}


def register_profile_section(section: ProfileSection, *, replace: bool = False) -> None:
    if section.key in _SECTIONS and not replace:
        raise ValueError(f"profile section {section.key!r} is registered twice; pass replace=True")
    _SECTIONS[section.key] = section


def profile_sections() -> list[ProfileSection]:
    return sorted(_SECTIONS.values(), key=lambda s: (s.order, s.key))
