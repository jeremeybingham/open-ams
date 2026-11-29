# SPDX-License-Identifier: AGPL-3.0-or-later
"""The public website (D-0076, D-0185): Wagtail pages served at ``/``.

Always installed, so its migrations run on every install; ``OPEN_AMS_WEBSITE`` switches it on. Off (the default),
``/`` redirects to the member portal, page URLs answer 404 and the page explorer and page menus are hidden in the
staff shell. One site per install: a data migration makes the home page and points the default Wagtail Site at it.
"""
