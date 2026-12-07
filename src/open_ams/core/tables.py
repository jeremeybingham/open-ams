# SPDX-License-Identifier: AGPL-3.0-or-later
"""Table columns shared by the staff screens."""

from wagtail.admin.ui.tables import BooleanColumn


class YesNoColumn(BooleanColumn):
    """Wagtail's tick or cross, read out as a translated "Yes" or "No" instead of "True" or "False" (#213)."""

    cell_template_name = "core/tables/yes_no_cell.html"
