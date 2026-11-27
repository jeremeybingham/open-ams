# SPDX-License-Identifier: AGPL-3.0-or-later
"""Groups: committees, boards, chapters and the like, with positions held for a term (D-0028, D-0134).

Above people in the core modules (D-0024). Only persons are group members; offices and companies are organizations.
Its catalogue sources (``catalogue.py``) are ``groups`` and ``group_memberships``, and it adds a
``group_memberships`` relation to ``people``; its field rules, member scopes and starter-role grants are in
``access.py``.
"""
