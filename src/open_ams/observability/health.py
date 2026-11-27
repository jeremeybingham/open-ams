# SPDX-License-Identifier: AGPL-3.0-or-later
"""Health and readiness (D-0099, D-0144), for Compose and Kubernetes checks.

``/healthz``: the process answers; it touches nothing else, so a database outage does not get web processes killed
and restarted. ``/readyz``: the database answers and every migration is applied, so the process can take traffic.
Once a process has seen every migration applied it only checks the database: its code does not change while it runs.
"""

from django.db import DatabaseError, connection
from django.db.migrations.executor import MigrationExecutor

_migrations_applied = False


def readiness() -> str | None:
    """None when ready, otherwise what is wrong: ``database`` or ``migrations`` (never the error text)."""
    global _migrations_applied
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except DatabaseError:
        return "database"
    if not _migrations_applied:
        try:
            executor = MigrationExecutor(connection)
            if executor.migration_plan(executor.loader.graph.leaf_nodes()):
                return "migrations"
        except DatabaseError:
            return "database"
        _migrations_applied = True
    return None
