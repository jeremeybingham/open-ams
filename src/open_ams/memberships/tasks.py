# SPDX-License-Identifier: AGPL-3.0-or-later
"""The memberships module's background jobs (D-0019)."""

from open_ams.jobs import schedule
from open_ams.memberships import lifecycle


@schedule("5 0 * * *", name="open_ams.memberships.apply_status_moves")
def apply_status_moves() -> None:
    """Just after midnight in the association's time zone: apply the status moves dated today or earlier (D-0036),
    then lapse the memberships whose grace period ended yesterday (D-0037)."""
    lifecycle.apply_due()
    lifecycle.lapse_after_grace()
