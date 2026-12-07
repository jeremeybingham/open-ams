# SPDX-License-Identifier: AGPL-3.0-or-later
"""The valid codes of a code list, for refusals that name a wrong code (#213)."""

from django.db import models
from django.utils.translation import gettext as _


def valid_codes(rows: models.QuerySet) -> str:
    """ "Valid codes: a, b." for the active rows given, by code; "There are none yet." when there are none."""
    codes = list(rows.filter(active=True).order_by("code").values_list("code", flat=True))
    if not codes:
        return _("There are none yet.")
    return _("Valid codes: %(codes)s.") % {"codes": ", ".join(codes)}
