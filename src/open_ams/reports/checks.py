# SPDX-License-Identifier: AGPL-3.0-or-later
"""The upgrade check (D-0171): after every ``migrate`` each report's definition is checked against the catalogue, and
one that no longer fits (a field renamed without a former key, a layer turned off) gets its ``problem`` set. Staff see
those reports in the work queue and on the reports page; ``manage.py check_reports`` lists them. The standard reports
(D-0174) are written first, so they are checked too."""

import logging
from typing import Any

log = logging.getLogger(__name__)


def on_post_migrate(sender: Any, using: str = "default", **kwargs: Any) -> None:
    from open_ams.reports.service import check_all
    from open_ams.reports.standard import sync

    if using != "default":
        return
    sync()
    found = check_all()
    if found:
        log.warning("reports no longer valid", extra={"fields": {"reports": [r.pk for r in found]}})
