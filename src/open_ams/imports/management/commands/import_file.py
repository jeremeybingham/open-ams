# SPDX-License-Identifier: AGPL-3.0-or-later
"""Import a file from the command line, as a named staff user (the staff screens at /admin/imports/ do the same, #184).

    manage.py import_file people members.csv --user EMAIL --mapping m1_members
    manage.py import_file people members.xlsx --user EMAIL --column "Last Name=family_name" --match-on member_number
    manage.py import_file people members.csv --user EMAIL --suggest --run --report report.csv

Without ``--run`` it stops after the test run. It runs the steps inline, not as jobs; prints counts, never rows.
"""

from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.management.base import BaseCommand, CommandError

from open_ams.imports import service
from open_ams.imports.models import ImportMapping, ImportRun
from open_ams.permissions import staff


class Command(BaseCommand):
    help = "Import a CSV or Excel file: test run, then (with --run) the import, then the report."

    def add_arguments(self, parser) -> None:
        parser.add_argument("importer", help="the importer key, for example people")
        parser.add_argument("file", type=Path)
        parser.add_argument(
            "--user", required=True, help="the email address of the staff user the import acts as (their permissions)"
        )
        parser.add_argument("--mapping", help="a ready-made mapping key or the name of a saved mapping")
        parser.add_argument("--column", action="append", default=[], help='"File column=field key"; repeatable')
        parser.add_argument("--suggest", action="store_true", help="map columns whose names match field names")
        parser.add_argument("--match-on", help="the field key rows are matched on")
        parser.add_argument("--run", action="store_true", help="import after the test run")
        parser.add_argument("--report", type=Path, help="write the report CSV here")

    def handle(self, *args, **options) -> None:
        user = get_user_model().objects.filter(email__iexact=options["user"], is_active=True).first()
        if user is None:
            raise CommandError("no active user with that email address")
        subject = staff(user)
        try:
            with options["file"].open("rb") as file:
                run = service.upload(file, options["file"].name, importer=options["importer"], by=subject)
            self.stdout.write(f"import {run.pk}: {run.row_count} rows, columns: {', '.join(run.headers)}")
            run = self._map(run, options, subject)
            service.start_test(run, by=subject, queue=False)  # run here, not as a job
            counts = service.test_run(run.pk)
            self.stdout.write(f"test run: {counts}")
            if options["run"]:
                service.start_import(ImportRun.objects.get(pk=run.pk), by=subject, queue=False)
                counts = service.run_import(run.pk)
                self.stdout.write(f"import: {counts}")
            if options["report"]:
                with options["report"].open("w", newline="", encoding="utf-8") as out:
                    service.report(ImportRun.objects.get(pk=run.pk), out, by=subject)
                self.stdout.write(f"report written to {options['report']}")
        except (ValidationError, PermissionDenied, LookupError) as error:
            raise CommandError("; ".join(getattr(error, "messages", [str(error)]))) from None

    def _map(self, run: ImportRun, options: dict, subject) -> ImportRun:
        if options["mapping"]:
            saved = ImportMapping.objects.filter(importer=run.importer, name=options["mapping"]).first()
            return service.use_mapping(run, saved or options["mapping"], by=subject)
        columns = service.suggest_columns(run) if options["suggest"] else {}
        for pair in options["column"]:
            column, sep, key = pair.rpartition("=")
            if not sep:
                raise CommandError(f'--column needs "File column=field key", got {pair!r}')
            columns[column] = key
        return service.set_mapping(run, columns=columns, match_on=options["match_on"], by=subject)
