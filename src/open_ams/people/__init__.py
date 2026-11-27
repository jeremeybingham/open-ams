# SPDX-License-Identifier: AGPL-3.0-or-later
"""People: persons, organizations, their relationships and contact points (D-0021, D-0026, D-0027, D-0033).

The bottom of the core modules (D-0024): it depends only on the platform. Its catalogue sources (``catalogue.py``)
are ``people``, ``organizations``, ``relationships``, ``email_addresses``, ``phones`` and ``addresses``; its field
rules, the member's "own record" scopes and the starter-role grants are in ``access.py``. Likely duplicates are found
by ``duplicates.py`` (nightly, ``tasks.py``) and merged by staff through ``merge.py`` (D-0030, D-0135).
"""
