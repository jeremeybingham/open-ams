# SPDX-License-Identifier: AGPL-3.0-or-later
"""The import framework and the people importer (D-0032, D-0136): reading files, mapping, the test run, the import,
matching, the report, retention and the command. Names, numbers and addresses are invented."""

import datetime
import io
import uuid

import pytest
from django.contrib.auth.models import Group as Role
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.management import call_command
from django.db import connection
from django.test import override_settings
from django.utils import timezone
from openpyxl import Workbook

from open_ams import history, imports
from open_ams.accounts.models import User
from open_ams.core.models import CustomFieldDefinition
from open_ams.history.models import AccessRecord
from open_ams.imports import service
from open_ams.imports.files import read
from open_ams.imports.models import ImportMapping, ImportRun
from open_ams.imports.retention import prune_import_rows
from open_ams.people.merge import merge_people
from open_ams.people.models import ContactType, DuplicatePair, EmailAddress, Person
from open_ams.permissions import staff
from tests.helpers import starter_code_lists

pytestmark = pytest.mark.django_db


def make_user(name: str, *roles: str) -> User:
    user = User.objects.create_user(f"{name}@example.org", password="a long passphrase here")
    for role in roles:
        user.groups.add(Role.objects.get(role__starter=role))
    return User.objects.get(pk=user.pk)


@pytest.fixture
def clerk():
    return staff(make_user("clerk", "membership"))


def csv_file(text: str) -> io.BytesIO:
    return io.BytesIO(text.encode("utf-8"))


MEMBERS = (
    "Member No,First Name,Last Name,Email,Phone\n"
    "1001,Ada,Quill,ada@example.org,555-010-0001\n"
    "1002,Bram,Oakes,bram@example.org,\n"
)
COLUMNS = {
    "Member No": "member_number",
    "First Name": "given_name",
    "Last Name": "family_name",
    "Email": "email",
    "Phone": "phone",
}


def uploaded(clerk, text: str = MEMBERS, columns: dict | None = None, match_on: str | None = "member_number"):
    run = service.upload(csv_file(text), "members.csv", importer="people", by=clerk)
    return service.set_mapping(run, columns=columns or COLUMNS, match_on=match_on, by=clerk)


def after_test(clerk, *args, **kwargs) -> ImportRun:
    run = uploaded(clerk, *args, **kwargs)
    service.start_test(run, by=clerk, queue=False)
    service.test_run(run.pk)
    return ImportRun.objects.get(pk=run.pk)


def after_import(clerk, *args, **kwargs) -> ImportRun:
    run = after_test(clerk, *args, **kwargs)
    service.start_import(run, by=clerk, queue=False)
    service.run_import(run.pk)
    return ImportRun.objects.get(pk=run.pk)


def report_rows(run: ImportRun, by) -> list[list[str]]:
    import csv

    out = io.StringIO()
    service.report(run, out, by=by)
    return list(csv.reader(io.StringIO(out.getvalue())))


# --- reading files ---


def test_a_csv_file_is_read_with_a_byte_order_mark_and_semicolons_and_blank_rows_dropped():
    data = "﻿Name;City\nAda;Lisbon\n;\nBram;Oslo\n".encode()
    assert read(io.BytesIO(data), "x.CSV") == (["Name", "City"], [["Ada", "Lisbon"], ["Bram", "Oslo"]])


def test_a_short_row_is_padded_and_trailing_blank_headers_dropped():
    assert read(csv_file("Name,City,\nAda\n"), "x.csv") == (["Name", "City"], [["Ada", ""]])


@pytest.mark.parametrize(
    ("data", "name", "message"),
    [
        (b"", "x.csv", "empty"),
        (b"Name,Name\nA,B\n", "x.csv", "same name"),
        (b"Name,\nA,B\n", "x.csv", "more cells"),
        (b",City\nA,B\n", "x.csv", "needs a name"),
        ("Name\nJosé\n".encode("latin-1"), "x.csv", "UTF-8"),
        (b"Name\nA\n", "x.pdf", "CSV file"),
        (b"not a zip", "x.xlsx", "could not be read"),
    ],
)
def test_unreadable_files_are_refused_with_a_message(data, name, message):
    with pytest.raises(ValidationError, match=message):
        read(io.BytesIO(data), name)


def test_an_excel_file_gives_text_cells_dates_as_iso_and_whole_numbers_without_a_decimal_point():
    book = Workbook()
    sheet = book.active
    sheet.append(["Member No", "Born", "Name"])
    sheet.append([1001, datetime.datetime(1980, 5, 17), "Ada"])
    sheet.append([None, None, None])
    sheet.append([1002.5, datetime.date(1990, 1, 2), " Bram "])
    data = io.BytesIO()
    book.save(data)
    data.seek(0)
    assert read(data, "members.xlsx") == (
        ["Member No", "Born", "Name"],
        [["1001", "1980-05-17", "Ada"], ["1002.5", "1990-01-02", "Bram"]],
    )


# --- upload and mapping ---


def test_upload_keeps_the_rows_and_suggests_columns_by_name(clerk):
    run = service.upload(csv_file(MEMBERS), "members.csv", importer="people", by=clerk)
    assert (run.status, run.row_count, run.headers) == ("uploaded", 2, list(COLUMNS))
    assert run.rows.get(number=2).values["Last Name"] == "Oakes"
    assert service.suggest_columns(run) == COLUMNS


def test_staff_without_the_import_permission_cannot_upload():
    reader = staff(make_user("reader", "read_only"))
    with pytest.raises(PermissionDenied):
        service.upload(csv_file(MEMBERS), "members.csv", importer="people", by=reader)


def test_an_unknown_importer_is_refused(clerk):
    with pytest.raises(LookupError):
        service.upload(csv_file(MEMBERS), "members.csv", importer="nothing", by=clerk)


def test_a_mapping_with_problems_is_refused_with_every_problem(clerk):
    run = service.upload(csv_file(MEMBERS), "members.csv", importer="people", by=clerk)
    columns = {"Nope": "given_name", "First Name": "shoe_size", "Last Name": "family_name", "Email": "family_name"}
    with pytest.raises(ValidationError) as error:
        service.set_mapping(run, columns=columns, match_on="member_number", by=clerk)
    text = " ".join(error.value.messages)
    for part in ("no column “Nope”", "“shoe_size” is not a field", "Two columns", "Map a column to “member_number”"):
        assert part in text


def test_a_field_the_staff_member_may_not_edit_cannot_be_mapped(clerk):
    # The birth date is sensitive (D-0101) and off until the association turns it on.
    run = service.upload(csv_file("Name,Born\nAda,1980-01-01\n"), "m.csv", importer="people", by=clerk)
    with pytest.raises(ValidationError, match="may not import into “birth_date”"):
        service.set_mapping(run, columns={"Name": "given_name", "Born": "birth_date"}, match_on=None, by=clerk)


def test_a_mapping_can_be_saved_and_used_again_and_a_ready_made_one_by_its_key(clerk):
    run = uploaded(clerk)
    saved = service.save_mapping(run, "Old system", by=clerk)
    assert ImportMapping.objects.get().columns == COLUMNS
    second = service.upload(csv_file(MEMBERS), "members.csv", importer="people", by=clerk)
    assert service.use_mapping(second, saved, by=clerk).columns == COLUMNS
    imports.register_mapping(
        imports.Mapping("test_members", importer="people", label="Test", columns={"Last Name": "family_name"})
    )
    assert service.use_mapping(second, "test_members", by=clerk).columns == {"Last Name": "family_name"}


# --- the test run ---


def test_the_test_run_records_outcomes_and_writes_nothing(clerk):
    Person.objects.create(given_name="Ada", family_name="Quill", member_number="1001")
    run = after_test(clerk, MEMBERS + "1003,,,,\n")
    assert run.status == "tested"
    assert run.test_counts == {"create": 1, "update": 1, "unchanged": 0, "error": 1, "duplicates": 0}
    assert Person.objects.count() == 1 and not EmailAddress.objects.exists()
    rows = {r.number: r for r in run.rows.all()}
    assert (rows[1].test_action, rows[1].test_messages) == ("update", ["email address added", "phone added"])
    assert rows[3].test_action == "error" and "given name or a family name" in rows[3].test_messages[0]
    assert report_rows(run, clerk)[1][-4:] == ["update", "email address added | phone added", "", "0"]


def test_start_test_queues_a_job_and_a_new_mapping_needs_a_new_test_run(clerk):
    run = uploaded(clerk)
    run = service.start_test(run, by=clerk)
    with connection.cursor() as cursor:
        cursor.execute("SELECT task_name, args->>'run_id' FROM procrastinate_jobs")
        assert cursor.fetchall() == [("open_ams.imports.test_import", str(run.pk))]
    service.test_run(run.pk)
    run = service.set_mapping(ImportRun.objects.get(pk=run.pk), columns=COLUMNS, match_on=None, by=clerk)
    assert (run.status, run.test_counts) == ("uploaded", {})
    with pytest.raises(ValidationError, match="not ready"):
        service.start_import(run, by=clerk, queue=False)


# --- the import ---


def test_the_import_creates_and_updates_and_records_it_in_the_history(clerk):
    ada = Person.objects.create(given_name="Ada", family_name="Quill", member_number="1001")
    run = after_import(clerk)
    assert run.status == "finished" and run.finished_at is not None
    assert run.counts == {"create": 1, "update": 1, "unchanged": 0, "error": 0, "duplicates": 0}
    bram = Person.objects.get(member_number="1002")
    assert bram.email_addresses.get().is_preferred
    assert ada.phones.get().number == "555-010-0001"
    assert history.events_for(bram).last().pgh_context["source"] == "import"
    assert history.events_for(bram).last().pgh_context["import_run"] == run.pk
    assert {r[-2] for r in report_rows(run, clerk)[1:]} == {str(ada.uuid), str(bram.uuid)}
    assert AccessRecord.objects.filter(action="download", target="import report").count() == 1


def test_importing_the_same_file_again_changes_nothing_and_blank_cells_clear_nothing(clerk):
    after_import(clerk)
    run = after_import(clerk, MEMBERS.replace("Quill,ada@example.org", ",ADA@example.org"))
    assert run.counts["unchanged"] == 2
    assert Person.objects.get(member_number="1001").family_name == "Quill"
    assert EmailAddress.objects.count() == 2


def test_a_bad_row_is_an_error_in_the_report_and_the_other_rows_go_in(clerk):
    run = after_import(clerk, MEMBERS.replace("bram@example.org", "not an address"))
    assert run.counts["create"] == 1 and run.counts["error"] == 1
    assert Person.objects.filter(member_number="1002").count() == 0
    assert "email" in run.rows.get(number=2).messages[0]


def test_a_new_person_like_someone_already_there_is_flagged_not_merged(clerk):
    Person.objects.create(given_name="Ada", family_name="Quill")
    run = after_import(clerk)
    assert run.test_counts["duplicates"] == 1 and run.counts["duplicates"] == 1
    assert DuplicatePair.objects.count() == 1 and Person.objects.count() == 3
    assert "1 possible duplicates flagged" in run.rows.get(number=1).messages


def test_rows_match_on_a_merged_uuid_and_an_unknown_uuid_is_an_error(clerk):
    survivor = Person.objects.create(given_name="Ada", family_name="Quill")
    merged = Person.objects.create(given_name="Ada", family_name="Quil")
    merged_uuid = merged.uuid
    merge_people(survivor, merged, by=clerk)
    text = f"UUID,Middle\n{merged_uuid},Rose\n{uuid.uuid4()},Lee\n"
    run = after_import(clerk, text, {"UUID": "uuid", "Middle": "middle_name"}, "uuid")
    survivor.refresh_from_db()
    assert survivor.middle_name == "Rose"
    assert run.rows.get(number=2).messages == ["No person has this UUID."]


def test_rows_match_on_email_but_not_when_two_people_share_it(clerk):
    kind = ContactType.objects.get(kind="email", code="home")
    for given in ("Ada", "Ida"):
        person = Person.objects.create(given_name=given, family_name="Quill")
        EmailAddress.objects.create(person=person, type=kind, email="shared@example.org")
    single = Person.objects.create(given_name="Bram", family_name="Oakes")
    EmailAddress.objects.create(person=single, type=kind, email="bram@example.org")
    text = "Email,Prefix\nSHARED@example.org,Dr\nBram@Example.org,Mx\n"
    run = after_import(clerk, text, {"Email": "email", "Prefix": "prefix"}, "email")
    assert run.rows.get(number=1).action == "error"
    single.refresh_from_db()
    assert single.prefix == "Mx"


def test_custom_fields_are_imported_and_can_be_the_match_key(clerk):
    person_kind = ContentType.objects.get_for_model(Person)
    CustomFieldDefinition.objects.create(record_kind=person_kind, key="old_id", label="Old ID", type="text")
    CustomFieldDefinition.objects.create(record_kind=person_kind, key="vip", label="VIP", type="boolean")
    Person.objects.create(given_name="Ada", family_name="Quill", custom={"old_id": "A-7"})
    text = "Old ID,VIP,Last\nA-7,yes,\nB-8,no,Oakes\nC-9,maybe,Rowe\n"
    columns = {"Old ID": "custom.old_id", "VIP": "custom.vip", "Last": "family_name"}
    run = after_import(clerk, text, columns, "custom.old_id")
    assert Person.objects.get(family_name="Quill").custom == {"old_id": "A-7", "vip": True}
    assert Person.objects.get(family_name="Oakes").custom == {"old_id": "B-8", "vip": False}
    assert run.rows.get(number=3).action == "error"


def test_a_failed_import_starts_again_where_it_stopped(clerk, monkeypatch):
    run = after_test(clerk)
    service.start_import(run, by=clerk, queue=False)
    calls = []
    original = service._apply

    def fail_second(run, row, subject):
        calls.append(row.number)
        if row.number == 2 and len(calls) == 2:
            raise RuntimeError("worker lost")
        return original(run, row, subject)

    monkeypatch.setattr(service, "CHUNK", 1)
    monkeypatch.setattr(service, "_apply", fail_second)
    with pytest.raises(RuntimeError):
        service.run_import(run.pk)
    run = ImportRun.objects.get(pk=run.pk)
    assert (run.status, run.error) == ("failed", "RuntimeError")
    service.start_import(run, by=clerk, queue=False)
    service.run_import(run.pk)
    assert calls == [1, 2, 2]
    assert ImportRun.objects.get(pk=run.pk).counts["create"] == 2


def test_the_job_refuses_when_the_staff_member_lost_the_permission(clerk):
    run = after_test(clerk)
    service.start_import(run, by=clerk, queue=False)
    clerk.user.groups.clear()
    with pytest.raises(PermissionDenied):
        service.run_import(run.pk)
    assert ImportRun.objects.get(pk=run.pk).status == "failed" and not Person.objects.exists()


# --- report and retention ---


def test_the_report_needs_the_view_permission_and_defuses_formulas(clerk):
    run = after_test(clerk, "Last Name\n=1+2\n", {"Last Name": "family_name"}, None)
    assert report_rows(run, clerk)[1][0] == "'=1+2"
    with pytest.raises(PermissionDenied):
        report_rows(run, staff(make_user("nobody")))


@override_settings(RETENTION_IMPORT_ROWS_DAYS=90)
def test_rows_are_pruned_after_the_retention_period_and_the_counts_stay(clerk):
    old = after_import(clerk)
    ImportRun.objects.filter(pk=old.pk).update(finished_at=timezone.now() - datetime.timedelta(days=91))
    never_run = service.upload(csv_file(MEMBERS), "m.csv", importer="people", by=clerk)
    ImportRun.objects.filter(pk=never_run.pk).update(created_at=timezone.now() - datetime.timedelta(days=91))
    recent = after_import(clerk)
    assert prune_import_rows() == 4
    old.refresh_from_db()
    assert old.rows_pruned_at is not None and old.counts["create"] == 2
    assert recent.rows.count() == 2
    with pytest.raises(ValidationError, match="deleted"):
        report_rows(old, clerk)


def test_import_runs_are_in_the_catalogue_without_their_rows():
    from open_ams import reporting

    source = reporting.catalogue.source("import_runs")
    assert "values" not in {f.key for f in source.fields}


# --- the command ---


def test_the_command_tests_imports_and_writes_the_report(clerk, tmp_path):
    path = tmp_path / "members.csv"
    path.write_text(MEMBERS.replace("Member No", "Member Number").replace("First Name", "Given Name"))
    out = io.StringIO()
    report = tmp_path / "report.csv"
    call_command(
        "import_file",
        "people",
        str(path),
        "--user=clerk@example.org",
        "--suggest",
        "--column=Last Name=family_name",
        "--match-on=member_number",
        "--run",
        f"--report={report}",
        stdout=out,
    )
    assert "test run: {'create': 2" in out.getvalue() and "import: {'create': 2" in out.getvalue()
    assert Person.objects.count() == 2
    assert report.read_text().splitlines()[0].endswith("Outcome,Messages,Record UUID,Possible duplicates")
    assert "Ada" not in out.getvalue()


@pytest.mark.django_db(transaction=True)
def test_the_worker_runs_the_test_run_and_the_import_jobs():
    starter_code_lists()  # an earlier transaction test's flush may have removed the contact types
    clerk = staff(make_user("clerk", "membership"))
    run = service.start_test(uploaded(clerk), by=clerk)
    call_command("worker", "--one-shot")
    run = service.start_import(ImportRun.objects.get(pk=run.pk), by=clerk)
    call_command("worker", "--one-shot")
    run = ImportRun.objects.get(pk=run.pk)
    assert (run.status, run.test_counts["create"], run.counts["create"]) == ("finished", 2, 2)
