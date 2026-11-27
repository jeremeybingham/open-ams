# SPDX-License-Identifier: AGPL-3.0-or-later
"""The import jobs (D-0019, D-0032). One import job runs at a time (a shared lock), so two files cannot race to
create the same person."""

from open_ams.imports import service
from open_ams.jobs import task

_LOCK = "open_ams.imports"


@task(name="open_ams.imports.test_import", lock=_LOCK)
def test_import(run_id: int) -> None:
    service.test_run(run_id)


@task(name="open_ams.imports.run_import", lock=_LOCK)
def run_import(run_id: int) -> None:
    service.run_import(run_id)
