# SPDX-License-Identifier: AGPL-3.0-or-later
"""Reporting views for outside tools (D-0073, D-0176): Metabase, Power BI, Excel Power Query and the like.

Off until staff turn it on with ``manage.py reporting_views enable``. Each ``ReportingSchema`` row is one PostgreSQL
schema (``reporting`` by default) holding one view per catalogue source, with columns named by field key, built for
one staff role: a view holds only the fields and rows a staff member with just that role would see through the
permission service, so the database role it is granted to sees no more. A second schema for a second staff role
(with the sensitive fields, say) is granted to a second database role.

Columns: ``_id`` (the row's key), one per field the role may see, one per former key of those fields (the same
value, so outside reports survive a rename), and ``_<relation>_id`` for each link to one row (the key of that row in
the target view). Links to several rows are left out: the other view has the key back. ``_about`` gives the layout
version, the role and when it was built; ``_columns`` describes every column.

The views run with the rights of the application's database user, so the reporting role needs no right on any table.
They are rebuilt (dropped and created in one transaction) by ``refresh``: after every ``migrate``, every night, and
soon after the role's permissions or scopes change. Before ``migrate`` they are dropped, so no migration is held up
by a view on a column it changes (D-0098). The SQL is fixed when the views are built: what depends on today must be
computed in the database.
"""

import logging
import re
from dataclasses import dataclass
from typing import Any

from django.conf import settings
from django.contrib.auth.models import Group
from django.db import connection, transaction
from django.db.models import Expression, F
from django.utils import timezone, translation

from open_ams import permissions
from open_ams.permissions import Subject, staff
from open_ams.reporting import Source, catalogue

log = logging.getLogger(__name__)

LAYOUT_VERSION = 1
SCHEMA_PATTERN = re.compile(r"^reporting(_[a-z0-9_]{1,40})?$")
ROLE_PATTERN = re.compile(r"^[a-z][a-z0-9_]{0,62}$")
_LOCK = 0x6F616D7376  # advisory lock key: one refresh at a time


class ViewError(Exception):
    """A reporting schema that cannot be built as asked."""


@dataclass(frozen=True)
class Column:
    name: str
    expression: Expression
    label: str
    type: str
    personal: bool = False
    former_key_of: str = ""


@dataclass(frozen=True)
class View:
    name: str
    label: str
    columns: tuple[Column, ...]
    sql: str  # the SELECT, with values written in


# --- the staff role as a subject ---


class _Groups:
    def __init__(self, group: Group) -> None:
        self._group = group

    def all(self) -> list[Group]:
        return [self._group]


class _RoleUser:
    """A staff member holding exactly one role and nothing else: what the views are built for."""

    is_active = True
    is_superuser = False
    is_staff = True
    pk = None

    def __init__(self, group: Group) -> None:
        self.groups = _Groups(group)
        self._perms = {
            f"{app}.{codename}"
            for app, codename in group.permissions.values_list("content_type__app_label", "codename")
        }

    def has_perm(self, permission: str) -> bool:
        return permission in self._perms


def role_subject(group: Group) -> Subject:
    return staff(_RoleUser(group))


# --- building ---


def _text(value: Any) -> str:
    return str(value) if value else ""


def columns_for(source: Source, subject: Subject) -> list[Column]:
    """The columns of one source's view for the subject; empty when it may see none of the source's fields."""
    fields: list[Column] = []
    for field in source.fields:
        if not permissions.can_see(subject, source.key, field.key):
            continue
        resolved = catalogue.resolve(source.key, field.key)
        label, kind = _text(resolved.label), str(resolved.type)
        expression = resolved.expression()
        fields.append(Column(field.key, expression, label, kind, resolved.personal))
        fields.extend(
            Column(old, expression, label, kind, resolved.personal, former_key_of=field.key)
            for old in field.former_keys
        )
    if not fields:
        return []
    links: list[Column] = []
    for relation in source.relations:
        if relation.many or not subject.has_perm(catalogue.source(relation.target).permission):
            continue
        expression = F(relation.lookup + "__pk")
        label = _text(relation.label) or relation.key
        links.append(Column(f"_{relation.key}_id", expression, label, "key"))
        links.extend(
            Column(f"_{old}_id", expression, label, "key", former_key_of=f"_{relation.key}_id")
            for old in relation.former_keys
        )
    columns = [Column("_id", F("pk"), "key", "key"), *fields, *links]
    names = [c.name for c in columns]
    if len(names) != len(set(names)):
        raise ViewError(f"Source {source.key!r} gives two columns the same name")
    return columns


def build_view(source: Source, subject: Subject) -> View | None:
    columns = columns_for(source, subject)
    if not columns:
        return None
    try:
        rows = permissions.scoped(subject, source.key).order_by()
        inner = rows.values(**{f"c{i}": c.expression for i, c in enumerate(columns)})
        sql, params = inner.query.sql_with_params()
    except ViewError:
        raise
    except Exception as error:  # a scope that needs a signed-in user, say
        raise ViewError(f"Source {source.key!r} cannot be built for this role: {type(error).__name__}") from error
    quote = connection.ops.quote_name
    select = ", ".join(f"rows.{quote(f'c{i}')} AS {quote(c.name)}" for i, c in enumerate(columns))
    body = connection.ops.compose_sql(sql, params)
    return View(source.key, _text(source.label), tuple(columns), f"SELECT {select} FROM ({body}) AS rows")


def build_views(group: Group) -> list[View]:
    """Every view for the role, in catalogue order."""
    subject = role_subject(group)
    with translation.override(settings.LANGUAGE_CODE), timezone.override(settings.TIME_ZONE):
        views = [build_view(source, subject) for source in catalogue.sources()]
    return [v for v in views if v is not None]


# --- writing to the database ---


def _q(name: str) -> str:
    return connection.ops.quote_name(name)


def _literal(value: Any) -> str:
    return connection.ops.compose_sql("%s", [value])


def _drop_views(cursor: Any, schema: str) -> None:
    cursor.execute("SELECT viewname FROM pg_views WHERE schemaname = %s", [schema])
    for (name,) in cursor.fetchall():
        cursor.execute(f"DROP VIEW IF EXISTS {_q(schema)}.{_q(name)} CASCADE")


def _create(cursor: Any, schema: str, view: View) -> None:
    target = f"{_q(schema)}.{_q(view.name)}"
    cursor.execute(f"CREATE VIEW {target} WITH (security_barrier) AS {view.sql}")
    cursor.execute(f"COMMENT ON VIEW {target} IS {_literal(view.label)}")
    for column in view.columns:
        note = f"{column.label} ({column.type})"
        if column.former_key_of:
            note += f"; former name of {column.former_key_of}"
        cursor.execute(f"COMMENT ON COLUMN {target}.{_q(column.name)} IS {_literal(note)}")


def _about(cursor: Any, schema: str, group: Group, views: list[View]) -> None:
    built = timezone.now()
    cursor.execute(
        f"CREATE VIEW {_q(schema)}._about AS SELECT {LAYOUT_VERSION}::integer AS layout_version, "
        f"{_literal(group.name)}::text AS staff_role, {_literal(built)}::timestamptz AS built_at"
    )
    rows = [
        (view.name, c.name, c.label, c.type, c.personal, c.former_key_of or None)
        for view in views
        for c in view.columns
    ]
    names = "view_name, column_name, label, type, personal, former_name_of"
    if rows:
        values = ", ".join(connection.ops.compose_sql("(%s, %s, %s, %s, %s, %s)", list(r)) for r in rows)
        sql = f"SELECT * FROM (VALUES {values}) AS c({names})"
    else:
        sql = "SELECT NULL::text, NULL::text, NULL::text, NULL::text, NULL::boolean, NULL::text WHERE false"
        sql = f"SELECT * FROM ({sql}) AS c({names})"
    cursor.execute(f"CREATE VIEW {_q(schema)}._columns AS {sql}")


def role_exists(name: str) -> bool:
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", [name])
        return cursor.fetchone() is not None


def create_db_role(name: str) -> None:
    """Create the database role (no login) the views are granted to; people's logins are made members of it."""
    if not ROLE_PATTERN.match(name):
        raise ViewError(f"{name!r} is not a database role name this command accepts")
    with connection.cursor() as cursor:
        cursor.execute(f"CREATE ROLE {_q(name)} NOLOGIN")


def check_names(schema: str, db_role: str) -> None:
    if not SCHEMA_PATTERN.match(schema):
        raise ViewError(f"The schema name must be 'reporting' or start with 'reporting_': {schema!r}")
    if not ROLE_PATTERN.match(db_role):
        raise ViewError(f"{db_role!r} is not a database role name this command accepts")
    with connection.cursor() as cursor:
        cursor.execute("SELECT current_user")
        if cursor.fetchone()[0] == db_role:
            raise ViewError("The reporting role must not be the application's own database user")


def refresh(target: Any) -> int:
    """Rebuild one reporting schema's views in one transaction; return how many source views it holds.

    ``target`` is a ``ReportingSchema``. With no role (deleted) the schema is left empty.
    """
    check_names(target.name, target.db_role)
    group = target.role
    views = build_views(group) if group is not None else []
    with transaction.atomic(), connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(%s)", [_LOCK])
        cursor.execute(f"CREATE SCHEMA IF NOT EXISTS {_q(target.name)}")
        cursor.execute(f"REVOKE ALL ON SCHEMA {_q(target.name)} FROM PUBLIC")
        _drop_views(cursor, target.name)
        if group is not None:
            for view in views:
                _create(cursor, target.name, view)
            _about(cursor, target.name, group, views)
        cursor.execute(f"GRANT USAGE ON SCHEMA {_q(target.name)} TO {_q(target.db_role)}")
        cursor.execute(f"GRANT SELECT ON ALL TABLES IN SCHEMA {_q(target.name)} TO {_q(target.db_role)}")
    return len(views)


def refresh_all() -> list[Any]:
    """Rebuild every reporting schema; a failure is kept on its row and logged, and the others still run."""
    from open_ams.reports.models import ReportingSchema

    done = []
    for target in ReportingSchema.objects.select_related("role"):
        try:
            count = refresh(target)
        except Exception as error:
            target.error = f"{type(error).__name__}: {error}"[:2000]
            target.save(update_fields=["error"])
            log.error("reporting views not built", extra={"fields": {"schema": target.name}})
        else:
            target.views, target.error, target.refreshed_at = count, "", timezone.now()
            target.save(update_fields=["views", "error", "refreshed_at"])
        done.append(target)
    return done


def drop(name: str) -> None:
    """Remove a schema and everything in it (``disable``)."""
    if not SCHEMA_PATTERN.match(name):
        raise ViewError(f"Not a reporting schema: {name!r}")
    with connection.cursor() as cursor:
        cursor.execute(f"DROP SCHEMA IF EXISTS {_q(name)} CASCADE")


def drop_views_everywhere(using: str = "default") -> None:
    """Before ``migrate``: drop the views of every reporting schema, so no migration waits on them. The schemas and
    their grants stay, and ``migrate`` builds the views again at its end."""
    from django.db import connections

    conn = connections[using]
    if "reports_reportingschema" not in conn.introspection.table_names():
        return
    with conn.cursor() as cursor:
        cursor.execute("SELECT name FROM reports_reportingschema")
        for (name,) in cursor.fetchall():
            if SCHEMA_PATTERN.match(name):
                _drop_views(cursor, name)


# --- signals ---


def _last_app_with_models() -> str:
    from django.apps import apps

    return [c for c in apps.get_app_configs() if c.models_module is not None][-1].label


def on_pre_migrate(sender: Any, using: str = "default", **kwargs: Any) -> None:
    drop_views_everywhere(using)


def on_post_migrate(sender: Any, using: str = "default", **kwargs: Any) -> None:
    # After the last app, so every module's and layer's grants are installed first.
    if using != "default" or sender.label != _last_app_with_models():
        return
    refresh_all()


def schedule_refresh(group_ids: set[int] | None = None) -> None:
    """Queue a rebuild after the transaction commits, when a reporting schema uses one of the groups."""
    from open_ams.reports.models import ReportingSchema

    used = ReportingSchema.objects.all()
    if group_ids is not None:
        used = used.filter(role_id__in=group_ids)
    if used.exists():
        from open_ams.reports.tasks import refresh_reporting_views

        transaction.on_commit(lambda: refresh_reporting_views.defer())


def on_group_permissions_changed(sender: Any, instance: Any, action: str, pk_set: Any = None, **kwargs: Any) -> None:
    if not action.startswith("post_"):
        return
    if isinstance(instance, Group):
        schedule_refresh({instance.pk})
    else:  # changed from the permission's side
        schedule_refresh(set(pk_set or ()) or None)


def on_role_saved(sender: Any, instance: Any, **kwargs: Any) -> None:
    schedule_refresh({instance.pk})


def on_group_deleted(sender: Any, instance: Group, **kwargs: Any) -> None:
    """A deleted role takes its views with it at once, before the row loses its role."""
    from open_ams.reports.models import ReportingSchema

    for name in ReportingSchema.objects.filter(role=instance).values_list("name", flat=True):
        with connection.cursor() as cursor:
            _drop_views(cursor, name)
