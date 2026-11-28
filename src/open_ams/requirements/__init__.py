# SPDX-License-Identifier: AGPL-3.0-or-later
"""Requirements tracking (D-0039 to D-0042). So far: credentials (D-0042, D-0165).

Above memberships in the core modules (D-0024), so it registers the "holds a credential type" eligibility check into
the memberships registry (``checks.py``). A credential is a license, designation or certification a person holds:
type (a code list), issuer, number, region, dates, status, where it came from and when it was last checked.
Checks with outside issuers are adapters a layer registers (``credentials.register_adapter``); manual entry always
works. Its catalogue source (``catalogue.py``) is ``credentials`` (and ``credential_types``), with a ``credentials``
relation added to ``people``; field rules, the member scope and starter-role grants are in ``access.py``.
"""
