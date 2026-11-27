# SPDX-License-Identifier: AGPL-3.0-or-later
"""The portal's pages, for its navigation and home page (D-0025, D-0075).

A module or layer adds a page from its ``AppConfig.ready``::

    register_page(PortalPage("invoices", _("Invoices"), "billing_portal:invoices", order=30))

``show`` decides per request whether the page is listed (a broker page only for brokers); it should be cheap.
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
