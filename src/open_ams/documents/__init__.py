# SPDX-License-Identifier: AGPL-3.0-or-later
"""Letters and certificates (D-0043, D-0169): documents made from templates as PDF files (WeasyPrint, D-0023).

- **Kinds** (``registry.py``): what can be issued and to whom. The core registers a letter of good standing, a
  membership certificate and a requirement completion certificate (``kinds.py``); modules above and layers add theirs
  with ``register_kind``.
- **Good standing** (``registry.py``): a person is in good standing when every registered check passes. The core
  checks an active membership with this association and no overdue requirement; billing (v0.3) and layers add theirs
  with ``register_standing_check``.
- **Issuing** (``service.py``): a member gets a document in the portal, staff from the member page or in a batch (a
  background job that also makes one PDF of the whole batch for printing). Each document is stored as issued, with a
  **check code**; the public check page (``/check/``) shows only the name, the kind, the date and whether it is
  valid. Staff may withdraw a document issued in error.
"""
