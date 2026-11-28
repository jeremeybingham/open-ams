# SPDX-License-Identifier: AGPL-3.0-or-later
"""Reporting views for outside tools (#82, D-0073, D-0176): one view per catalogue source in a ``reporting`` schema,
built for one staff role and granted to a database role that can read nothing else. Names are invented."""

import pytest
from django.apps import apps
from django.contrib.auth.models import Group, Permission
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import DatabaseError, connection, transaction

from open_ams import reporting
from open_ams.people.models import Person
from open_ams.permissions.models import Role
from open_ams.reporting import Field, Source
from open_ams.reports import outside, tasks
from open_ams.reports.models import ReportingSchema

pytestmark = pytest.mark.django_db


def read_only() -> Group:
    return Group.objects.get(role__starter="read_only")


def enable(role: str = "Read-only", schema: str = "reporting", db_role: str = "open_ams_test_reporting") -> None:
    call_command("reporting_views", "enable", "--role", role, "--schema", schema, "--db-role", db_role)


def views(schema: str = "reporting") -> set[str]:
    with connection.cursor() as cursor:
        cursor.execute("SELECT viewname FROM pg_views WHERE schemaname = %s", [schema])
        return {name for (name,) in cursor.fetchall()}


def columns(view: str, schema: str = "reporting") -> list[str]:
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT column_name FROM information_schema.columns WHERE table_schema = %s AND table_name = %s "
            "ORDER BY ordinal_position",
            [schema, view],
        )
        return [name for (name,) in cursor.fetchall()]


def fetch(sql: str) -> list[tuple]:
    with connection.cursor() as cursor:
        cursor.execute(sql)
        return cursor.fetchall()


def test_enable_builds_one_view_per_source_with_columns_named_by_field_key():
    person = Person.objects.create(given_name="Ada", family_name="Example")
    enable()
    found = views()
    assert {"people", "memberships", "_about", "_columns"} <= found
    assert columns("people")[:2] == ["_id", "uuid"]
    assert "family_name" in columns("people")
    assert "_person_id" in columns("memberships")
    assert fetch("SELECT _id, family_name FROM reporting.people") == [(person.pk, "Example")]
    assert fetch("SELECT layout_version, staff_role FROM reporting._about") == [(1, "Read-only")]
    target = ReportingSchema.objects.get(name="reporting")
    assert target.views == len(found) - 2 and target.error == "" and target.refreshed_at


def test_the_views_hold_only_what_the_role_may_see():
    enable()
    # a sensitive field (D-0101) is off and needs its own permission; the read-only role has neither
    assert "birth_date" not in columns("people")
    staff_only = Group.objects.create(name="Groups only")
    staff_only.permissions.add(Permission.objects.get(codename="view_group", content_type__app_label="groups"))
    Role.objects.create(group=staff_only)
    enable("Groups only", "reporting_groups", "open_ams_test_groups")
    assert "groups" in views("reporting_groups")
    assert "people" not in views("reporting_groups")


def test_the_database_role_reads_the_views_and_nothing_else():
    Person.objects.create(given_name="Ada", family_name="Example")
    enable()
    with connection.cursor() as cursor:
        cursor.execute("SET ROLE open_ams_test_reporting")
        try:
            cursor.execute("SELECT count(*) FROM reporting.people")
            assert cursor.fetchone() == (1,)
            with pytest.raises(DatabaseError), transaction.atomic():
                cursor.execute("SELECT count(*) FROM people_person")
        finally:
            cursor.execute("RESET ROLE")


def test_a_renamed_field_keeps_its_former_key_as_a_column():
    source = Source(
        key="test_people",
        model="people.Person",
        label="Test people",
        permission="people.view_person",
        fields=(Field("family_name", former_keys=("surname",)),),
    )
    reporting.catalogue._sources[source.key] = source
    try:
        Person.objects.create(given_name="Ada", family_name="Example")
        enable()
        assert columns("test_people") == ["_id", "family_name", "surname"]
        assert fetch("SELECT surname FROM reporting.test_people") == [("Example",)]
        assert fetch(
            "SELECT former_name_of FROM reporting._columns WHERE view_name = 'test_people' AND column_name = 'surname'"
        ) == [("family_name",)]
    finally:
        del reporting.catalogue._sources[source.key]


def test_a_role_with_a_scope_that_needs_a_signed_in_user_is_refused_and_nothing_is_left():
    role = read_only().role
    role.scopes = ["own_person"]
    role.save()
    with pytest.raises(CommandError):
        enable()
    assert not ReportingSchema.objects.exists()
    assert fetch("SELECT 1 FROM pg_namespace WHERE nspname = 'reporting'") == []


def test_names_are_checked():
    with pytest.raises(CommandError):
        enable(schema="public")
    with pytest.raises(CommandError):
        enable(db_role="Robert'); DROP TABLE x;--")
    with pytest.raises(CommandError):
        enable(role="No such role")


def test_before_migrate_the_views_are_dropped_so_a_migration_can_change_their_columns():
    enable()
    alter = "ALTER TABLE people_person ALTER COLUMN family_name TYPE varchar(300)"
    with pytest.raises(DatabaseError), transaction.atomic(), connection.cursor() as cursor:
        cursor.execute(alter)  # a view uses the column
    outside.on_pre_migrate(sender=None)
    assert views() == set()
    with transaction.atomic(), connection.cursor() as cursor:
        cursor.execute(alter)
    outside.refresh_all()
    assert "people" in views()


def test_after_migrate_the_views_are_built_once():
    enable()
    outside.on_pre_migrate(sender=None)
    outside.on_post_migrate(sender=apps.get_app_config("people"))  # not the last app: nothing yet
    assert views() == set()
    last = [c for c in apps.get_app_configs() if c.models_module is not None][-1]
    outside.on_post_migrate(sender=last)
    assert "people" in views()


def test_a_change_to_the_role_queues_a_rebuild(monkeypatch, django_capture_on_commit_callbacks):
    queued = []
    monkeypatch.setattr(tasks.refresh_reporting_views, "defer", lambda **kw: queued.append(kw))
    enable()
    group = read_only()
    with django_capture_on_commit_callbacks(execute=True):
        group.permissions.remove(Permission.objects.get(codename="view_person", content_type__app_label="people"))
    assert len(queued) == 1
    with django_capture_on_commit_callbacks(execute=True):
        Group.objects.create(name="Unrelated").permissions.add(Permission.objects.first())
    assert len(queued) == 1  # not a role the views use
    outside.refresh_all()
    assert "people" not in views()


def test_a_deleted_role_takes_its_views_with_it():
    enable()
    read_only().delete()
    assert views() == set()
    target = ReportingSchema.objects.get()
    assert target.role is None
    outside.refresh_all()
    assert views() == set()


def test_a_failed_rebuild_is_kept_on_the_row(monkeypatch):
    enable()

    def broken(group):
        raise outside.ViewError("broken on purpose")

    monkeypatch.setattr(outside, "build_views", broken)
    outside.refresh_all()
    assert "broken on purpose" in ReportingSchema.objects.get().error
    assert "people" in views()  # the last good build stays
    with pytest.raises(CommandError):
        call_command("reporting_views", "refresh")


def test_disable_drops_the_schema():
    enable()
    call_command("reporting_views", "disable", "--schema", "reporting")
    assert not ReportingSchema.objects.exists()
    assert fetch("SELECT 1 FROM pg_namespace WHERE nspname = 'reporting'") == []


def test_columns_prints_markdown(capsys):
    enable()
    call_command("reporting_views", "columns")
    out = capsys.readouterr().out
    assert "## reporting.people" in out
    assert "| `family_name` |" in out
