# SPDX-License-Identifier: AGPL-3.0-or-later
"""Memberships: membership types, memberships held here or with other associations, and their terms (D-0034,
D-0035, D-0037).

Above groups in the core modules (D-0024). Types are data, edited by staff under Settings in the admin
(``wagtail_hooks.py``); layers add eligibility checks, benefit flags, types and validators through ``registry.py``.
``terms.py`` works out term dates, runs the eligibility checks and grants terms. Its catalogue sources
(``catalogue.py``) are ``membership_types``, ``memberships`` and ``membership_terms``, and it adds a ``memberships``
relation to ``people`` and ``organizations``; its field rules, member scopes and starter-role grants are in
``access.py``. Status moves are the lifecycle service's (#69).
"""
