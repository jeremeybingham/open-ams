# SPDX-License-Identifier: AGPL-3.0-or-later
"""The reports module's background job and its retention step (D-0019, D-0108, D-0171)."""

from open_ams.jobs import register_pruner, task
from open_ams.reports import service


@task(name="open_ams.reports.run_report")
def run_report(run_id: int) -> None:
    service.run_in_background(run_id)


@register_pruner("report results")
def prune_report_results() -> int:
    return service.prune_results()
