# SPDX-License-Identifier: AGPL-3.0-or-later
"""Staff essentials (#187, D-0205): notes on people and organizations, light tasks and the one staff search box.

Above people in the core modules (D-0024). Notes are kept on the member page and the organization page; tasks link to
any record a module registers with ``links.register`` (people and organizations here) and show on "My tasks" (a
dashboard tile) and, when overdue, in "Needs attention". The search box is a registry of providers
(``search.register_provider``): people, organizations and groups here, a layer adds its own identifiers (an NRDS ID).
Permissions and starter-role grants are in ``access.py``; the catalogue sources ``notes`` and ``tasks`` in
``catalogue.py``.
"""
