# SPDX-License-Identifier: AGPL-3.0-or-later
"""The member portal at ``/portal/`` (D-0075, D-0142): a mobile-first shell with its own look, the profile page, and
a registry modules and layers add their pages to (``register_page``)."""

from open_ams.portal.registry import PortalPage, pages, register_page

__all__ = ["PortalPage", "pages", "register_page"]
