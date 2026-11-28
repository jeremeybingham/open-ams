# SPDX-License-Identifier: AGPL-3.0-or-later
"""``manage.py reporting_views``: the reporting views for outside tools (D-0073, D-0176).

reporting_views enable --role "Read-only" [--schema reporting] [--db-role open_ams_reporting]
reporting_views refresh          # rebuild every reporting schema now
reporting_views list             # the schemas, their roles and their last build
reporting_views columns [--schema reporting]   # the views and columns, as markdown
reporting_views disable --schema reporting     # drop the schema and its views; the database role stays
"""

from typing import Any

from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError, connection

from open_ams.reports import outside
from open_ams.reports.models import ReportingSchema


class Command(BaseCommand):
    help = "Turn on, rebuild, list or turn off the reporting views for outside tools."

    def add_arguments(self, parser: Any) -> None:
        sub = parser.add_subparsers(dest="action", required=True)
        enable = sub.add_parser("enable", help="Create a reporting schema for a staff role and build its views.")
        enable.add_argument("--role", required=True, help="the staff role (group name) the views are built for")
        enable.add_argument("--schema", default="reporting")
        enable.add_argument("--db-role", help="the database role granted the views (default open_ams_<schema>)")
        sub.add_parser("refresh", help="Rebuild every reporting schema.")
        sub.add_parser("list", help="List the reporting schemas.")
        columns = sub.add_parser("columns", help="Print the views and their columns as markdown.")
        columns.add_argument("--schema", default="reporting")
        disable = sub.add_parser("disable", help="Drop a reporting schema and its views.")
        disable.add_argument("--schema", required=True)

    def handle(self, *args: Any, **options: Any) -> None:
        try:
            getattr(self, "_" + options["action"])(options)
        except outside.ViewError as error:
            raise CommandError(str(error)) from error

    def _enable(self, options: dict) -> None:
        schema = options["schema"]
        db_role = options["db_role"] or f"open_ams_{schema}"
        outside.check_names(schema, db_role)
        try:
            group = Group.objects.get(name=options["role"])
        except Group.DoesNotExist:
            raise CommandError(f"No staff role named {options['role']!r}") from None
        if ReportingSchema.objects.filter(name=schema).exists():
            raise CommandError(f"Schema {schema!r} is on already; 'refresh' rebuilds it")
        if not outside.role_exists(db_role):
            try:
                outside.create_db_role(db_role)
            except DatabaseError as error:
                raise CommandError(
                    f"Could not create the database role ({type(error).__name__}). Ask the database administrator "
                    f"to run: CREATE ROLE {connection.ops.quote_name(db_role)} NOLOGIN;  then run this again."
                ) from None
            self.stdout.write(f"Created database role {db_role} (no login).")
        target = ReportingSchema.objects.create(name=schema, role=group, db_role=db_role)
        outside.refresh_all()
        target.refresh_from_db()
        if target.error:
            error = target.error
            target.delete()
            outside.drop(schema)
            raise CommandError(f"The views could not be built, so nothing was turned on: {error}")
        self.stdout.write(f"Schema {schema}: {target.views} views for staff role {group.name!r}, granted to {db_role}.")

    def _refresh(self, options: dict) -> None:
        failed = 0
        for target in outside.refresh_all():
            if target.error:
                failed += 1
                self.stdout.write(f"{target.name}: FAILED {target.error}")
            else:
                self.stdout.write(f"{target.name}: {target.views} views")
        if failed:
            raise CommandError(f"{failed} reporting schema(s) could not be built")

    def _list(self, options: dict) -> None:
        targets = list(ReportingSchema.objects.select_related("role"))
        if not targets:
            self.stdout.write("Reporting views are off.")
        for t in targets:
            role = t.role.name if t.role else "(role deleted: no views)"
            state = f"error: {t.error}" if t.error else f"{t.views} views, built {t.refreshed_at:%Y-%m-%d %H:%M} UTC"
            self.stdout.write(f"{t.name}: staff role {role!r}, database role {t.db_role}; {state}")

    def _columns(self, options: dict) -> None:
        try:
            target = ReportingSchema.objects.select_related("role").get(name=options["schema"])
        except ReportingSchema.DoesNotExist:
            raise CommandError(f"No reporting schema {options['schema']!r}") from None
        if target.role is None:
            raise CommandError("Its staff role was deleted, so it has no views")
        for view in outside.build_views(target.role):
            self.stdout.write(f"\n## {target.name}.{view.name}: {view.label}\n")
            self.stdout.write("| Column | Label | Type | Personal |\n|---|---|---|---|")
            for c in view.columns:
                label = c.label + (f" (former name of `{c.former_key_of}`)" if c.former_key_of else "")
                self.stdout.write(f"| `{c.name}` | {label} | {c.type} | {'yes' if c.personal else 'no'} |")

    def _disable(self, options: dict) -> None:
        schema = options["schema"]
        deleted, _ = ReportingSchema.objects.filter(name=schema).delete()
        if not deleted:
            raise CommandError(f"No reporting schema {schema!r}")
        outside.drop(schema)
        self.stdout.write(f"Dropped schema {schema}. The database role and its logins stay; drop them if unused.")
