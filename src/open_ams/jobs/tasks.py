# SPDX-License-Identifier: AGPL-3.0-or-later
"""Scheduled jobs of the jobs module itself."""

from open_ams.jobs.core import schedule
from open_ams.jobs.retention import run_pruners


@schedule("30 2 * * *", name="open_ams.jobs.prune")
def prune() -> None:
    """Nightly retention pruning (D-0108), at 02:30 in the association's time zone."""
    run_pruners()
