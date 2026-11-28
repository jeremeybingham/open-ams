# SPDX-License-Identifier: AGPL-3.0-or-later
"""``manage.py check_reports``: check every report against the catalogue (D-0171), print the ids and problems of those
that no longer fit and exit 1 when there are any. ``migrate`` runs the same check."""

from typing import Any

from django.core.management.base import BaseCommand, CommandError

from open_ams.reports.service import check_all


class Command(BaseCommand):
    help = "List reports whose definitions no longer fit the reporting catalogue."

    def handle(self, *args: Any, **options: Any) -> None:
        found = check_all()
        for report in found:
            self.stdout.write(f"report {report.pk}: {report.problem}")
        if found:
            raise CommandError(f"{len(found)} report(s) no longer fit the catalogue")
        self.stdout.write("All reports fit the catalogue.")
